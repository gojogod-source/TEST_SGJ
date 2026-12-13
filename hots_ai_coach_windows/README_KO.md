# HOTS AI Coach v0.3.0 — Windows 빌드 준비본

## 중요한 안내
이 ZIP 자체에는 Windows `.exe`가 들어 있지 않습니다. Windows에서 EXE를 만들 수 있도록 소스 코드와 빌드 설정을 담은 프로젝트입니다.

## 가장 쉬운 빌드 방법 (Windows PC)
1. Python 3.11을 설치합니다. (빌드하는 PC에서만 필요)
2. 이 폴더에서 `build_windows.bat`을 더블클릭합니다.
3. 완료되면 `dist\HOTS_AI_Coach\HOTS_AI_Coach.exe`가 생성됩니다.

이 방법은 개발/빌드 PC에 Python이 필요합니다. 완성된 EXE를 실행하는 사용자 PC에는 Python이 필요하지 않도록 PyInstaller가 런타임을 묶습니다.

## GitHub Actions로 빌드
1. GitHub에 빈 저장소를 만듭니다.
2. 이 프로젝트의 파일을 저장소에 업로드합니다.
3. 저장소의 Actions 탭에서 `Build Windows EXE`를 선택합니다.
4. `Run workflow`를 누릅니다.
5. 작업 완료 후 `Artifacts`에서 `HOTS_AI_Coach_Windows` ZIP을 내려받습니다.
6. ZIP을 풀고 `HOTS_AI_Coach.exe`를 실행합니다.

## 현재 구현 범위
- Windows 데스크톱 GUI (Tkinter)
- `.StormReplay` 파일 선택
- 영웅 이름 입력
- 리플레이 헤더, 상세 정보, 초기화 데이터 읽기 시도
- 게임/메시지/트래커 이벤트 개수 집계
- 결과 JSON 저장: `문서\HOTS_AI_Coach\outputs`

## 아직 구현되지 않은 기능
- 신뢰성 있는 플레이어-영웅 매핑 및 영웅 선택 필터
- 사망/위치/교전 타임라인 정밀 분석
- 상세 전술 평가와 대안 전략
- 실제 사용자 리플레이로 검증

## 주의
Replay parser API와 지원 빌드는 리플레이 버전에 따라 달라질 수 있습니다. 실제 `.StormReplay` 파일로 검증한 뒤 필요한 부분을 조정해야 합니다. 이 버전을 완성된 AI 코치로 간주하지 마세요.
