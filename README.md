# Haazy Web

Haazy 모바일 앱의 기능을 브라우저에서 사용하는 독립 React 웹앱입니다. JavaScript/JSX, React 19, Vite 7, CSS와 브라우저 DOM을 사용합니다. 모바일 기준은 haazy-app develop의 `cf0f3c0210275f794fb716bad370e6604fb9248e`입니다.

운영 웹: [haazy-web.vercel.app](https://haazy-web.vercel.app/login)

## 시작하기

Node.js 22.12 이상과 npm이 필요합니다. 저장소를 클론하고 다음 명령을 실행합니다.

```sh
npm ci
npm test
npm run build
python3 demo/preview.py
```

합성 미리보기는 `http://127.0.0.1:4173/login`에서 실행됩니다. 운영 데이터는 사용하지 않습니다.

## 맥에서 실제 Haazy 서버에 연결

```sh
npm ci
npm run connected
```

[http://127.0.0.1:3000/login](http://127.0.0.1:3000/login)을 열고 **Haazy 서버 연동** 표시를 확인합니다. 로컬 프록시는 정해진 HTTPS/WSS API 경로만 전달합니다. DB에는 직접 접속하지 않습니다. 브라우저에서 로그인한 후 글을 작성하거나 수정하면 운영 서버에 반영됩니다. 종료할 때는 로그아웃한 뒤 터미널에서 Ctrl+C를 누릅니다.

학교 이메일 로그인은 기존 API를 사용합니다. Google 로그인은 기존 서버에 웹 클라이언트 ID가 설정되어 있고 Google에도 웹 Origin이 등록되어 있어야 합니다.

## 비밀번호 찾기

`/login/reset-password`에서 학교 이메일로 받은 숫자 6자리를 확인한 뒤 새 비밀번호를 입력합니다. 변경 토큰은 화면을 떠나거나 만료되면 폐기합니다. 변경 후 새 비밀번호로 로그인하세요.

먼저 서버 전체에 `/auth/user/password-reset/otp/send`, `/otp/verify`, `/otp/complete`를 제공하는 버전을 배포한 뒤 웹을 배포합니다. 기존 웹과 앱은 32자리 복구 경로를 계속 사용할 수 있습니다.

## Vercel 빌드

```sh
npm run build:vercel
```

이 명령은 `.vercel/output`에 Vercel Build Output을 만듭니다. 배포하지는 않습니다. HTTP API는 웹과 동일한 출처 경로를 사용하고, 실시간 채팅은 기존 서버의 WSS에 연결합니다. 인증 API 응답은 캐시하지 않습니다. 환경 변수 파일, GitHub/Vercel 인증 정보와 빌드 산출물은 커밋하지 않습니다.

Vercel 빌드는 스크립트와 스타일 파일명이 포함된 HTML에서 버전 값을 만들어 `/version.json`에 기록합니다. 로그인한 탭은 화면이 보일 때 매분, 탭에 돌아올 때는 최근 확인 후 30초가 지났으면 새 버전을 확인합니다. 상단에 **새 버전**이 표시되면 작성 중인 내용을 먼저 저장한 뒤 버튼을 눌러 같은 페이지를 다시 열 수 있습니다. 이 기능이 없던 버전에서 열어 둔 탭은 한 번 직접 새로고침해야 합니다.

## 메뉴를 다시 열었을 때

홈의 심부름·분실물·커뮤니티·공지 섹션, 전체보기와 각 게시판의 읽기 목록은 같은 로그인에서 마지막으로 성공한 결과를 메모리에 보관합니다. 다시 방문하면 첫 렌더에서 목록을 표시합니다. 성공 직후 3초 안에는 같은 조회를 생략하고, 그 이후에는 목록을 표시하면서 다시 조회합니다. 서버에 보내는 검색어나 페이지가 바뀌면 별도 결과를 사용합니다. 게시판에서 상세 글을 연 경우 브라우저 뒤로가기와 화면의 돌아가기 모두 해당 방문의 필터와 페이지를 복원합니다. 전체보기에서 앞 페이지를 재사용하더라도 최초 조회의 3초 기준을 유지합니다.

글과 관련 사진·댓글·상태 등이 성공적으로 변경되면 해당 게시판의 홈·전체보기·목록 결과를 무효화합니다. 네트워크 오류나 5xx에서는 기존 목록에 재시도 버튼을 표시합니다. 권한 거부는 해당 목록을 제거하고, 로그아웃·세션 교체·새로고침은 메모리 보관을 끝냅니다. 상세, 이미지 바이트, 포인트, 프로필, 관리자 화면, 채팅과 알림은 각각 기존 조회 경로를 사용합니다. 현재 화면을 떠난 검색 조건은 최근 사용 순서로 정리하며 목록 결과 보관 한도는 32개입니다.

`tests/list-navigation.py`는 격리 연결 리스너에서 실제 로그인·메뉴 이동·글 변경을 실행하고 목록 응답에 800ms 지연을 줍니다. 이전 버전과의 비교에는 같은 스크립트의 `--baseline`을 사용합니다. `npm test`는 오래된 응답의 폐기, 권한 실패, 빈 목록, 개수 제한도 검사합니다.

## 오프라인 채팅 읽기

HTTPS 또는 localhost에서 빌드를 열고 온라인으로 로그인한 뒤 채팅방을 조회합니다. Service Worker 설치를 마치면 연결이 끊겨도 `/`, `/chats`, `/chats/방번호`에서 저장한 대화를 읽을 수 있습니다. 기존 탭 세션이 유효한 새로고침이나 탭 복제에서만 이어집니다. 별도로 연 빈 탭, 세션을 잃은 브라우저 재시작, 세션 만료 후에는 온라인 로그인이 필요합니다.

- 앱 셸과 빌드에 포함된 공개 정적 파일만 Cache Storage에 보관합니다. API·인증 응답은 캐시하지 않습니다.
- 이 브라우저의 전용 localStorage 영역에 조회한 방 최대 20개와 방별 최근 50건을 마지막 조회 후 최대 7일간 표시합니다. 기간이 지난 항목은 다음 접근 때 정리합니다. 전체 크기에 따라 더 적게 보관할 수 있습니다. 사진과 링크는 안내 문구로 대체합니다. 다른 기기로 동기화되지 않습니다.
- 공유 기기에서는 채팅 목록의 **이 기기의 오프라인 저장 → 저장한 채팅 지우기**를 사용하거나 로그아웃하세요. 브라우저에 저장된 텍스트는 기기에 접근할 수 있는 사람이 열람할 수 있습니다. 사이트 데이터와 Web Locks를 사용할 수 없으면 저장 기능이 제한됩니다.
- 오프라인 화면에서는 전송·삭제·신고·읽음 처리를 예약하거나 실행하지 않습니다. 연결을 복구하면 프로필과 현재 화면을 다시 조회하고 온라인 읽음 처리를 재개합니다. 열지 않은 방은 다시 조회하기 전까지 마지막 저장 상태입니다.

`npm run build:vercel` 후 `python3 tests/offline-chat.py`로 로컬 Chromium에서 실제 Service Worker와 합성 API를 함께 확인할 수 있습니다. Playwright와 Chromium이 필요하며 실행 경로는 `CHROMIUM_BIN`으로 지정합니다.

## 채팅 메시지 사용법

- 말풍선을 우클릭하거나 메시지 메뉴(…)를 열면 답장과 복사, 본인 메시지의 ‘삭제하기’를 선택할 수 있습니다. 사진과 글을 모두 삭제할 수 있을 때는 글만 지울지, 사진만 지울지 먼저 고릅니다. 키보드로는 메뉴 버튼에서 Enter를 누르고 방향키로 이동합니다. Esc로 닫습니다. 공유 글은 제목만 복사하고, 직접 입력한 일반 링크는 그대로 복사합니다.
- 상대방의 메시지 메뉴에서 ‘메시지 신고’를 선택하거나 메시지 아래 ‘신고’를 누릅니다. 신고 화면에서 선택한 메시지 번호를 확인하고 사유를 입력한 뒤 ‘신고 접수’를 누릅니다.
- 답장 아이콘을 누르면 인용 미리보기가 열립니다. 답장은 원문에서 최대 80자를 추린 한 줄과 답장 본문을 기존 텍스트 메시지로 저장합니다. 인용을 포함해 최대 1,000자입니다. 글이 없는 사진은 ‘사진’으로 인용합니다. 답장 복사는 본문만 복사합니다.
- 일부라도 삭제된 메시지에는 답장할 수 없습니다. 작성 중 원문이 삭제되면 인용만 취소하고 작성한 글과 첨부는 유지합니다. 전송 직전에도 원문을 다시 확인하며, 확인에 실패하면 전송을 중단합니다.
- 새 답장의 인용 부분을 누르거나 키보드로 Enter 또는 Space를 누르면 같은 방의 원문으로 이동합니다. 현재 목록에 없으면 원문 ID 바로 다음 값을 배타적 커서로 사용해 최대 한 쪽만 조회합니다. 불러오는 중에는 취소 버튼이나 Esc로 중단할 수 있습니다. 검색 필터는 이동 성공 시 해제됩니다.
- 이전 답장은 ID가 없어 인용문만 표시합니다. 인용문을 비교해 원문을 추측하지 않습니다. 삭제됐거나 열람할 수 없는 원문은 이동할 수 없습니다. 이미 보낸 인용 문구는 그대로 유지되며 구버전 클라이언트에도 두 줄로 표시됩니다.
- 서버에서 사진 묶음 이관을 완료하고 `docs/sql/chat-replies.sql`을 적용한 뒤 서버 전체를 먼저 업데이트합니다. 방 응답의 `replyReferenceSupported`가 참일 때만 글과 사진 캡션에 `replyToMessageId` 십진 문자열을 보냅니다. 구버전 서버에는 기존 평문 인용을 보냅니다.
- 방 응답에서 `albumSupported`를 제공하는 서버에서는 사진을 5장까지 골라 한 메시지에 담을 수 있습니다. JPEG·PNG 파일의 합계는 5 MiB 이하여야 합니다. 미리 보기에서 개별 사진을 빼거나 글을 함께 보낼 수 있습니다. 실패 후 같은 방에서 같은 선택과 글로 재시도하면 기존 요청 ID를 사용합니다.
- 바로 앞 메시지와 방·발신자 ID·한국 날짜가 같고 3분 이내라면 프로필과 이름을 한 번만 표시합니다. 이어지는 말풍선의 메뉴에서도 프로필을 열 수 있습니다. 본인 이름은 말풍선에 표시하지 않습니다.
- 전송 후 20분까지 본인 글과 사진, 사진에 붙인 글을 삭제할 수 있습니다. 서버가 보내는 각 항목의 기한이 있어야 메뉴에 표시됩니다. 최종 기한은 서버에서 확인합니다. 사진 삭제는 해당 메시지의 사진 전체에 적용됩니다. 글과 사진은 각각 독립적으로 삭제됩니다. 기존에 보낸 인용은 바뀌지 않습니다.
- DB 이관 후 모든 서버를 먼저 업데이트하고 웹을 배포합니다. 기존 앱과 구버전 웹에는 첫 사진만 보입니다. 구버전 서버에서는 기존 단일 사진 API와 별도 글 전송을 유지하며, 사진 전송을 확인하고 글만 실패했다면 글만 다시 보냅니다.

## 합성 브라우저 회귀 검사

Python Playwright와 Chromium이 있는 환경에서 아래 명령을 실행합니다. Chromium 경로가 `/usr/bin/chromium`과 다르면 `CHROMIUM_BIN`을 지정합니다.

```sh
npm test
npm run build:vercel
python3 tests/random-matching.py
python3 tests/password-reset.py
python3 tests/chat-actions.py
python3 tests/chat-reply-jump.py
python3 tests/chat-album.py
python3 tests/chat-continuity.py
python3 tests/chat-copy.py
python3 tests/chat-report.py
for test in tests/*-state.py tests/board-entry.py tests/board-photos.py tests/lost-prefix.py \
  tests/list-entry.py tests/route-entry.py tests/reset-entry.py tests/chat-composer.py \
  tests/chat-history.py tests/chat-photos.py tests/chat-participants.py tests/room-refresh.py; do
  python3 "$test" || exit 1
done
```

`tests/isolated_web.py`가 로컬 빌드 파일과 합성 응답을 브라우저에 직접 제공합니다. 별도 서버나 학교 계정은 필요하지 않습니다. 세 화면 폭(320·390·1440px)에서 가입과 프로필, 운영 처리, 글·사진 저장, 검색과 복귀, 채팅·초대, 키보드 이동을 확인합니다.

### 화면별 JS·CSS 요청 수와 용량 비교

`npm run build:vercel` 후 `python3 tests/route-size.py`를 실행합니다. 각 시나리오는 새 브라우저 컨텍스트에서 실제 로그인 폼으로 시작합니다. 홈을 거치는 경로는 메뉴로 이동합니다. 커뮤니티는 목록에서 처음 글을 열 때의 누적 합계와 글 주소로 바로 진입할 때의 합계를 따로 표시합니다.

요청한 JS와 CSS 빌드 파일을 하나씩 gzip 6단계로 압축해 종류별 요청 수와 본문 크기, 두 종류의 합계를 출력합니다. 중복 요청도 포함합니다. 실행 환경이나 압축기에 따라 결과가 달라질 수 있으므로 같은 환경에서 변경 전후를 비교하세요. 글꼴, 사진, API 응답, HTTP 헤더와 CDN 캐시 효과는 이 수치에서 제외합니다.

## 디자인 검수 시작

프로젝트 폴더에서 `npm run build`를 먼저 실행하고, Python 3으로 합성 미리보기를 시작합니다.

```sh
python3 demo/preview.py
```

브라우저에서 **http://127.0.0.1:4173/login** 을 엽니다. 합성 계정은 `demo@dgsw.hs.kr`, 비밀번호는 `demo-only`입니다. 포트를 바꾸려면 `--port 4180`을 붙입니다. 종료는 Ctrl+C입니다.

이 모드는 로컬에서 만든 빌드와 합성 응답을 로컬에서 제공합니다. 로그인, 탐색, 게시글·사진·대화 읽기, 화면 전환, 검색과 필터를 검수할 수 있습니다. 표본에 없는 상세와 서버 쓰기는 안내를 표시합니다. 실시간 대화·가입·게시글 등록 등을 시험하려면 아래 격리 API 모드를 사용합니다.

| 검수 경로 | 볼 부분 |
| --- | --- |
| `/`, `/login` | 1440px 본문과 보조 패널, 390px 가로 스크롤 카드와 하단 탐색, 로그인 폼 |
| `/explore`, `/community`, `/errands/new` | 분실물·심부름 필터와 이미지, 글 상세와 작성 |
| `/chats` | 대화 선택, 데스크톱 분할 보기, 모바일 대화 전환 및 메시지 검색 |
| `/me`, `/settings`, `/inbox` | 활동 지표, 설정, 받은 알림 |

## 디자인 근거

[Haazy 디자인 섹션](https://www.figma.com/design/AK4dMuDVZkCkw5hgx05KVy/haazy?node-id=228-1218)의 개별 화면 11개와 모바일 구현을 대조했습니다.

| 영역 | Figma 프레임과 웹 적용 |
| --- | --- |
| 홈 | `1768:2027`의 심부름 카드와 상태 표시, 분실물·커뮤니티 피드. `175:2783`의 포스터와 공지는 실제 앱의 HomeFeed·PosterEvent에도 있어 데스크톱 보조 영역에 배치했습니다. |
| 로그인 | `16:2741`과 `534:1029`를 비교했습니다. 실제 LoginScreen의 장식 워드마크가 있는 전자를 채택했습니다. 검은 버튼·밑줄 입력·Archivo Black 제목, 파란 하트와 초록 꽃을 사용했습니다. 한국어 입력·Google 버튼은 앱과 일치시켰습니다. |
| 전체보기·글 | `1547:1679`의 카드 그리드와 둥근 필터, `1785:2448`의 작성자·사진·반응, `64:606`의 사진 선택·제목·본문·보상 폼. 등록 한도와 필수 입력은 실제 API 기준입니다. |
| 채팅 | `602:777`의 대화 목록, `1694:10139`의 좌우 말풍선과 입력창을 연결했습니다. 1000px 이상은 목록과 대화를 함께 표시합니다. |
| 내 정보·설정 | Android `537:900`의 프로필·활동 수치·메뉴 카드, `897:2076`의 그룹 설정을 웹으로 옮겼습니다. API가 제공하는 항목을 노출합니다. |

워드마크, 마스코트, 로그인 장식, 기본 이미지, 홍보 포스터와 Archivo Black은 해당 앱 자산을 사용합니다. 한국어는 기기의 Pretendard·Apple SD Gothic Neo·Noto Sans 계열을 사용하므로 OS에 따라 자폭이 달라질 수 있습니다. Figma 전체 화면을 페이지 배경으로 사용하지 않습니다.

Archivo Black은 [SIL Open Font License](public/brand/ArchivoBlack-OFL.txt)에 따라 배포합니다. 브라우저는 모든 글리프를 담은 WOFF2를 먼저 읽고, 불러올 수 없으면 원본 TTF를 사용합니다. 원본을 교체할 때는 FontTools와 Brotli를 설치한 환경에서 다음 명령으로 WOFF2도 갱신합니다.

```sh
python3 -c "from fontTools.ttLib.woff2 import compress; compress('public/brand/ArchivoBlack-Regular.ttf', 'public/brand/ArchivoBlack-Regular.woff2')"
```

## 실제 서버 계약으로 개발

Node 22.12 이상, npm, 격리된 Haazy 서버가 필요합니다. 같은 출처에 서버가 있는 구성은 기본 브라우저 origin을 사용합니다. 별도 개발 서버는 시작 시 `VITE_API_ORIGIN`을 지정합니다. 이 값은 브라우저에 공개되는 **주소**입니다.

```sh
npm ci
VITE_API_ORIGIN=http://127.0.0.1:18492 npm run demo -- --port 5173 --strictPort
```

격리된 서버는 별도로 준비합니다. 서버 JAR, DB 초기화 파일, 운영 환경 파일과 자격 증명은 이 저장소에 없습니다. 운영 서버를 대상으로 쓰기 테스트를 실행하지 마세요.

```sh
npm test
npm run build
# 위 로컬 서버와 Vite가 실행 중이어야 합니다.
# Python playwright 패키지 및 Chromium 필요. macOS에서는 CHROMIUM_BIN을 Chrome 실행 파일로 지정합니다.
python3 tests/browser.py
python3 tests/design.py
```

## 모바일 기능과 웹 경로

| 모바일 진입점 | 웹 경로와 동작 |
| --- | --- |
| Login, Signup, EmailVerification, guides | /login, /signup, /guides. 이메일 인증·가입, 일반 로그인, 설정된 Google 계정, 안내 문서 |
| Home, register, lost-found | /, /write, /explore. 홈 검색, 포스터, 글 종류 선택, 심부름·분실물 필터 |
| random-matching | /errands/random. 홈의 랜덤 매칭에서 레버를 누르거나 아래로 당겨 모집 중인 글을 뽑고, 결과의 상세 보기 또는 신청하기를 선택합니다. |
| CommunityScreen·PostEditor·댓글 | /community, /community/new, /community/:id 및 /edit. 기존 JSON과 사진 multipart, 인증 이미지, 좋아요·댓글·답글·수정·삭제·공유·신고 |
| lost-found/write·detail | /lost, /lost/new, /lost/:id 및 /edit. 유형·날짜·장소, 위치 권한, 사진·AI 초안, 완료, 문의 대화 |
| errands·errands-write·errand-detail | /errands, /errands/new, /errands/:id 및 /edit. 신청·철회·선정·랜덤 매칭, 완료·취소 요청, 응답·검토 의견 |
| chat·info·chat-members | /chats, /chats/new, /chats/:id 및 /members. 목록, 회원 검색, 1:1·그룹, STOMP, 본문 검색, 사진 전송·저장·삭제, 초대·퇴장 |
| notification-inbox·notifications·notices | /inbox, /settings/notifications, /notices 및 상세. 읽음, 새 알림 표시, 초대 수락·거절, 계정별 알림·기존 모바일 기기 설정 |
| mypage·public-profile·profile-edit | /me, /members/:id, /me/edit. 프로필 및 활동 수치 |
| mypost·myerrand·mypoint | /me/posts, /me/errands, /me/points. 내가 쓴 글, 요청·활동·신청, 잔액·거래내역·브라우저별 충전 체험 |
| myconfig·google-link·blocks·withdrawal | /settings, /settings/google, /settings/password, /me/blocks, /settings/withdraw. 계정 연결, 비밀번호, 차단과 탈퇴 사전 확인 |
| inquiries·report·reports | /me/inquiries, /me/report, /me/reports. 문의·신고 접수와 결과 |
| admin·admin-support·admin-reviews | /admin/users, /admin/inquiries, /admin/reports, /admin/reviews. 권한별 회원·포인트·문의·신고·심부름 검토 및 공지 관리 |

## 동작 및 검증 범위

홈의 캡슐 뽑기는 haazy-app `22502955`의 추천 흐름을 따릅니다. 현재 사용자의 차단 목록과 신청 내역, 모집 목록을 읽어 본인 글과 차단된 작성자, 신청한 글, 수행자가 정해진 글을 제외합니다. 결과를 열 때 상세 정보를 다시 확인하며 **신청하기**를 눌러야 신청 요청이 전송됩니다. 재시도에는 같은 요청 ID를 사용합니다. 작성자가 상세에서 신청자를 무작위로 선정하는 기존 **랜덤 매칭**은 별도로 유지됩니다.

키보드의 Enter 또는 Space로 레버를 작동할 수 있습니다. 동작 줄이기가 켜져 있으면 바로 결과를 확인하며, 동작 중에도 **결과 바로 보기**로 건너뛸 수 있습니다. 로컬 합성 미리보기에서는 조회만 가능하고 신청과 재시도는 격리 브라우저 검사에서 검증합니다.

브라우저 뒤로가기, 직접 링크, 기본 링크 열기, 메뉴 키보드 이동, 네이티브 폼·dialog, 포커스 표시와 동작 줄이기 설정을 적용했습니다. 인증 이미지는 확인된 동일 API 경로에서 받아 객체 URL로 표시하며 화면 종료 시 해제합니다. 로그인 정보는 탭 단위이고 웹은 액세스 만료 후 다시 로그인합니다. 새로고침으로 메모리의 갱신 토큰이 사라진 경우에는 로그아웃의 서버 폐기를 확인할 수 없습니다.

미리보기의 이메일·AI 모의 응답, 첨부 실패 시 중복 방지, 키보드 이동 검사는 미리보기 실행 뒤 `python3 tests/preview.py`로 재실행합니다.

### 2차 검수 기록

- JavaScript/JSX 단위 검사 4개와 Vite 빌드를 통과했습니다. Spring Boot 4.1.0과 MariaDB 11.4의 별도 합성 DB에서 `tests/browser.py`의 16개 브라우저 시나리오를 통과했습니다. 두 사진의 등록 및 픽셀 순서, 분실물 완료, 심부름 신청·선정·완료 요청 및 의뢰자 동의, STOMP 대화·사진·공유, 문의 처리, 관리자 공지 CRUD와 일반 회원 조회, 알림 설정·포인트 조회를 포함합니다.
- 1차 검수 JAR의 기반인 서버 PR #110에는 대기 명단 GET과 퇴장 DELETE가 없었습니다. 이번 서버 스냅샷의 [대기 명단](https://github.com/DGSWASAP/haazy-server/blob/fbf421809e829b8aafb5e2904537f7ca81b35608/src/main/java/com/haazy/org/backend/chat/controller/ChatInvitationController.java#L38)과 [퇴장](https://github.com/DGSWASAP/haazy-server/blob/fbf421809e829b8aafb5e2904537f7ca81b35608/src/main/java/com/haazy/org/backend/chat/controller/ChatRoomController.java#L74)을 확인했습니다. 실제 초대와 새로고침 후의 대기 명단, 알림함 수락, 퇴장 HTTP 204, 퇴장한 회원의 방 목록과 남은 회원의 메시지 보존을 검증했습니다. WebSocket 단절만 모의한 경우 실시간 표시가 주기 조회로 전환되고 실제 서버에서 기록을 읽었습니다.
- 같은 합성 응답으로 로그인·홈·전체보기·대화방을 1440×960, 390×844, 320×568에서 대조했습니다. 모바일 입력창과 하단 탐색 간격은 두 폭 모두 11px입니다. 320×423 및 390×423의 줄어든 뷰포트에서 입력창과 도구 영역의 경계 및 한국어 단어 줄바꿈을 확인했습니다.
- 휴대용 모드에서 `python3 tests/round2.py`와 `python3 tests/preview.py`로 로그인 오류·로딩, 검색 빈 결과, 키보드 포커스, 초대 창 닫기와 늦은 조회·수락 응답, IME 조합, 이전 메시지 탐색 중 새 메시지 도착, 뒤로가기·새로고침을 재현할 수 있습니다. 지연·실패·장문·외부 API 응답은 브라우저에서 모의합니다. 테스트는 로컬 Chromium과 Python Playwright가 필요합니다. 다른 로컬 포트는 각각 `HAAZY_PREVIEW_PORT`와 `HAAZY_UI_PORT`로 지정합니다.
- axe-core 4.14.1로 로그인·홈·전체보기·게시글 상세·심부름 작성·대화·설정·마이페이지를 세 폭에서 검사했습니다. WCAG 2/2.1 A·AA 자동 검출 위반은 24회 검사에서 0건입니다.

실제 Google 계정 및 웹 origin 설정, 학교 메일 전달, 외부 AI, 탭을 닫은 상태의 푸시, 실기기 Safari/Android 키보드·IME와 화면 낭독은 검증하지 않았습니다. 웹 브라우저에서는 받은 알림함을 사용할 수 있습니다. 지원 서버의 기기 푸시 등록 대상은 iOS/Android입니다. 일부 보안·운영 절차와 모든 역할·상태의 조합은 이 UI 검수 범위 밖입니다.

이 저장소에는 웹 소스와 합성 검수 자료를 담았습니다. 서버 JAR는 별도로 준비합니다.
