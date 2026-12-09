# RE2 Annotated Map - Survivor's Notes 1.6.0

## English

- **Classic REbirth on Steam.** The mod now works with the SourceNext 1.1.0 `bio2.exe` used by Classic REbirth conversions of the Steam release, such as the Steam Enhancement Pack (`rebirth` folder) and the RE:Enhance 4.x installer (`RE_ENHANCE` folder). Copy the ZIP contents into the folder containing `bio2.exe` and launch `bio2.exe`.
- **Works alongside other mods that hook the same code.** If another mod (for example RE:Enhance 4.x) already redirects a function the map uses, the mod now keeps that redirect and calls through it instead of refusing to load.
- Upgrading: close the game and extract the ZIP over the old files, keeping your `scripts/RE2.AnnotatedMap.ini`.

## 한국어

- **Steam판 Classic REbirth 지원.** Steam판을 Classic REbirth로 변환한 구성(Steam Enhancement Pack의 `rebirth` 폴더, RE:Enhance 4.x 설치 프로그램의 `RE_ENHANCE` 폴더)에서 쓰는 SourceNext 1.1.0 `bio2.exe`를 지원합니다. ZIP 내용을 `bio2.exe`가 있는 폴더에 복사하고 `bio2.exe`로 실행하세요.
- **같은 코드를 후킹하는 다른 모드와 함께 동작.** 다른 모드(예: RE:Enhance 4.x)가 지도에 쓰는 함수를 이미 가로채고 있으면 적용을 거부하지 않고, 그 후크를 유지한 채 이어서 호출합니다.
- 업그레이드: 게임을 종료하고 ZIP을 기존 파일 위에 풀되, `scripts/RE2.AnnotatedMap.ini`는 유지하세요.
