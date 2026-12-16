import { Client, ReconnectionTimeMode } from "@stomp/stompjs";
import { apiUrl, getValidAccessToken } from "../api";
import { positiveId } from "../id";
import { subscribeSession } from "../../session";
import { parseChatJson, toMessage } from "./chatApi";

export function watchChatRooms({ onUpdate, onReady, onUnavailable }) {
  if (document.querySelector('meta[name="haazy-fixture"]')) {
    onUnavailable();
    return {setRooms(){},close(){}};
  }
  const subscriptions = new Map();
  let roomIds = [];
  let subscriptionTimer;
  let authenticationTimer;
  let needsCatchUp = false;
  let closed = false;

  const client = new Client({
    brokerURL: import.meta.env.MODE === "vercel"
      ? "wss://haazy-aws.duckdns.org/ws"
      : apiUrl("/ws").replace(/^http(s?):/, "ws$1:"),
    connectionTimeout: 10000,
    reconnectDelay: 1500,
    maxReconnectDelay: 30000,
    reconnectTimeMode: ReconnectionTimeMode.EXPONENTIAL,
    heartbeatIncoming: 10000,
    heartbeatOutgoing: 10000,
    // React Native may strip the trailing STOMP null terminator from text frames.
    appendMissingNULLonIncoming: false,
    async beforeConnect() {
      try {
        const token = await getValidAccessToken();
        if (!closed) client.connectHeaders = { Authorization: `Bearer ${token}` };
      } catch (error) {
        if (closed) return;
        onUnavailable();
        await client.deactivate();
        if (!closed && error.status !== 401)
          authenticationTimer = setTimeout(() => client.activate(), 5000);
      }
    },
    onConnect() {
      needsCatchUp = true;
      subscribeRooms();
    },
    onStompError() {
      if (!closed) onUnavailable();
    },
    onWebSocketClose() {
      clearTimeout(subscriptionTimer);
      subscriptionTimer = undefined;
      subscriptions.clear();
      if (!closed) onUnavailable();
    },
  });

  function subscribeRooms() {
    if (closed || !client.connected || subscriptionTimer !== undefined) return;
    for (const [id, pair] of subscriptions) {
      if (roomIds.includes(id)) continue;
      pair.forEach(subscription => subscription.unsubscribe());
      subscriptions.delete(id);
    }

    const id = roomIds.find(roomId => !subscriptions.has(roomId));
    if (!id) {
      if (needsCatchUp) {
        needsCatchUp = false;
        onReady();
      }
      return;
    }

    const topic = `/topic/chat.${id}`;
    subscriptions.set(id, [
      client.subscribe(topic, frame => {
        if (closed || !roomIds.includes(id)) return;
        let message;
        try {
          message = toMessage(parseChatJson(frame.body), id);
        } catch {
          return;
        }
        onUpdate(id, message);
      }),
      client.subscribe(`${topic}.reads`, frame => {
        if (closed || !roomIds.includes(id)) return;
        let receipt;
        try {
          const data = parseChatJson(frame.body);
          if (positiveId(data.chatRoomId) !== id) return;
          receipt = { readerId: positiveId(data.readerId), position: positiveId(data.lastReadMessageId) };
        } catch {
          return;
        }
        onUpdate(id, undefined, receipt);
      }),
    ]);
    needsCatchUp = true;
    // Two subscriptions per room. Stay below the server's 20 subscriptions per second.
    subscriptionTimer = setTimeout(() => {
      subscriptionTimer = undefined;
      subscribeRooms();
    }, 125);
  }

  function close() {
    if (closed) return;
    closed = true;
    clearTimeout(authenticationTimer);
    clearTimeout(subscriptionTimer);
    unsubscribeSession();
    void client.deactivate({ force: true });
  }

  const unsubscribeSession = subscribeSession((_, event) => {
    if (event.reason !== "refresh") close();
  });
  client.activate();
  return {
    setRooms(ids) {
      roomIds = ids;
      subscribeRooms();
    },
    close,
  };
}
