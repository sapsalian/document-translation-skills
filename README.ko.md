# Document Translation Skills

**문서는 그대로, 언어만 바꾸세요.**

PDF와 EPUB 문서를 원하는 언어로 번역하면서 도표, 그림, 수식, 링크, 목차와 서식을 가능한 한 보존하는 오픈소스 AI 에이전트 스킬입니다.

[English README](README.md) · [테스트 결과](tests/RESULTS.md)

**배포 상태:** 소스 코드 및 ZIP 파일의 첫 업로드가 진행 중입니다. 아래 링크는 업로드 후 활성화됩니다.

## 설치하기

- [PDF 번역 스킬 ZIP](dist/pdf-translate-preserving-format.zip?raw=true)
- [EPUB 번역 스킬 ZIP](dist/translate-epub-preserving-format.zip?raw=true)
- [OpenAI 플러그인 테스트용 통합 ZIP](dist/document-translation-skills-openai.zip?raw=true)

ChatGPT에서 스킬 업로드 기능을 사용할 수 있다면 개별 ZIP 파일을 등록하고 문서를 첨부하세요. Codex 등은 해당 호스트의 스킬 설치 경로에 스킬 폴더를 넣습니다.

## 사용 예시

- “이 논문을 한국어로 번역해 줘. 수식, 표, 그림, 참고문헌은 유지해 줘.”
- “이 EPUB을 일본어로 번역해 줘. 목차, 챕터, 기존 스타일과 그림은 유지해 줘.”
- “이 파일을 서식 유지해서 번역해 줘.” → 대상 언어를 먼저 질문합니다.

긴 문서는 번역 구간을 나누고, 지원되는 환경에서는 병렬로 처리하며, 용어를 통일하고 체크포인트를 관리합니다. 스크립트는 추출·재조립·검증을 담당하고 실제 번역은 AI 모델이 수행합니다.

## 실문서 테스트

CDC PDF 포스터 영어→일본어, W3C PDF 영어→독일어·아랍어, Peter Rabbit EPUB 영어→스페인어를 실제 파일로 검증했습니다. EPUB의 이미지 29개와 CSS 3개는 바이트 단위로 그대로 보존했습니다. PDF는 문서 종류에 맞는 처리 방식을 선택해야 하며 완벽한 원본 재현이나 모든 언어의 품질을 보장하지 않습니다.

[상세 시험 결과와 한계](tests/RESULTS.md)

## 향후 계획

Claude용 스킬도 동일 저장소에서 공유 로직과 플랫폼별 패키징을 분리해 관리할 예정입니다. 아직 Claude용 설치·실행 검증이나 OpenAI 공개 플러그인 등록은 완료되지 않았습니다.

MIT 라이선스 · 문제 제보 및 기여 환영.
