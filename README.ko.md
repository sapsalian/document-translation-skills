# Document Translation Skills

**글자는 옮기고, 문서는 그대로.**

PDF나 EPUB 전체를 원하는 언어로 번역해, 쪽 구성·단·표·그림·수식·링크·각주·목차를 살린 새 PDF·EPUB으로 돌려주는 에이전트 스킬입니다.

[English](README.md) · [시험 결과](tests/RESULTS.md) · [문제 제보](https://github.com/sapsalian/document-translation-skills/issues)

![PDF 속 그래프의 번역 전과 후: 축과 범례 글자가 한국어로 바뀜](docs/figure-labels.ko.png)

```bash
npx skills add sapsalian/document-translation-skills
```

터미널을 쓰지 않는다면 [설치](#설치)에서 Claude·ChatGPT 앱에 올리는 방법을 보세요.

![원본과 번역본 비교](docs/comparison.gif)

[PDF 비교](docs/pdf-comparison.png) · [EPUB 비교](docs/epub-comparison.png)

## 왜 만들었나

보통 번역 도구는 글자만 뽑아서 번역한 글을 돌려줍니다. 그림은 설명하던 문단과 떨어지고, 표는 숫자 나열이 되고, 각주는 어느 문장에 붙었는지 잃고, 전자책은 장 구분이 사라집니다.

이 스킬은 AI 에이전트가 문맥을 보며 번역하고, 문서를 다시 짜고, 넘겨주기 전에 결과를 검수하게 합니다.

| | 보통의 번역 | 이 스킬 |
|---|---|---|
| 결과 | 텍스트 | 새 PDF·EPUB 파일 |
| 번역 언어 | 정해진 경우가 많음 | 말한 언어 어느 것이든, 안 말하면 먼저 물어봄 |
| 레이아웃 | 사라짐 | PDF는 원본 쪽 틀 위에 다시 조판, EPUB은 원본 태그·리소스를 재사용 |
| 긴 문서 | 놓치기 쉬움 | 문단 번호를 나눠 맡고, 용어표를 공유하고, 합칠 때 검사 |
| 검수 | 사람이 직접 | 빠진 문단, 숫자, 인용, 용어, 남은 원문, 구조 검사, epubcheck, 눈 검수 |

## 스킬 두 개

| 스킬 | 대상 | 지키는 것 |
|---|---|---|
| [`pdf-translate`](skills/pdf-translate/SKILL.md) | 논문, 보고서, 매뉴얼, 일반 문서, 스캔본 | 쪽 크기, 단, 옆단, 머리글·바닥글, 표(표로 다시 만듦), 그림(글자만 교체), LaTeX 수식, 링크와 인용, 검색되는 글자 |
| [`epub-translate`](skills/epub-translate/SKILL.md) | 전자책, 문서집 | 모든 XHTML 태그와 속성, CSS, 글꼴, 그림(속 글자 교체), 링크, 각주, 표, spine, NCX, nav |

번역 언어는 어떤 언어든 됩니다. 언어별 글꼴, 크기, 줄 간격, 줄바꿈, 쓰기 방향은 `lang.py`에 있습니다. 아랍어·히브리어처럼 오른쪽에서 왼쪽으로 쓰는 언어는 쪽과 책 전체가 오른쪽부터 흐르고, 수식·코드·SVG·링크는 왼쪽부터 유지됩니다.

## 설치

**터미널에서 한 번에:** `npx skills add sapsalian/document-translation-skills`를 실행하고 쓰는 에이전트를 고르면 두 스킬이 모두 설치됩니다.

**Claude (웹·데스크톱 앱):** [`dist/`](dist)(또는 최신 릴리스)에서 `pdf-translate.skill`, `epub-translate.skill`을 내려받아 Claude 앱에서 스킬을 관리하는 곳에 올립니다. 코드 실행이 켜져 있어야 합니다.

**Claude Code 플러그인** (2.1.275 이상):

```text
/plugin install document-translation-skills --marketplace sapsalian/document-translation-skills
```

직접 넣으려면 `skills/pdf-translate`, `skills/epub-translate` 폴더를 `~/.claude/skills/`(모든 프로젝트) 또는 `.claude/skills/`(한 프로젝트)에 넣습니다.

**ChatGPT:** 스킬 화면에서 [`dist/`](dist)의 `pdf-translate.zip`, `epub-translate.zip`을 가져옵니다.

**Codex 등:** `scripts/`, `assets/`를 포함한 스킬 폴더를 그 프로그램이 지원하는 스킬 위치에 넣습니다. [platforms/](platforms) 참고.

그다음 문서를 첨부하고 이렇게 말하면 됩니다.

> 이 PDF 한국어로 번역해줘.

> Translate this EPUB into Spanish.

> 이 문서 서식 유지해서 번역해줘. ← 어떤 언어로 할지 먼저 물어봅니다

### 필요한 것

스크립트는 에이전트의 작업 환경에서 돌아갑니다. Python 3.10 이상과 다음이 필요합니다.

- PDF: `pdfplumber`, `Pillow`, Chromium을 포함한 `playwright`, Poppler(`pdftoppm`), 번역 언어 글꼴(Noto CJK, Noto Sans Arabic 등). 선택: 대체 조판용 `pymupdf`, `matplotlib`.
- EPUB: `lxml`, `Pillow`, 그림에 글자를 얹을 글꼴. 선택: Java와 epubcheck, 그림 속 글자 위치를 찾는 `tesseract`.

스킬 폴더에서 `python3 scripts/preflight.py --lang 언어코드`를 실행하면 부족한 것을 알려 줍니다. 아무것도 설치하지 않습니다. Chromium은 샌드박스를 켠 채로 돌아갑니다. 샌드박스를 켤 수 없는 환경(컨테이너에서 root로 실행할 때 등)에서는 `--allow-unsandboxed`를 허락하지 않는 한 대체 조판을 씁니다.

번역 API나 계정은 쓰지 않습니다. 대화하는 모델이 직접 번역합니다.

## 어떻게 동작하나

1. **번역 언어 정하기** — 요청에서 읽거나 물어봅니다. 짐작하지 않습니다.
2. **원본 파악** — 모든 쪽·문서, 문단 번호, 단, 그림, 링크, 이미지, 반복 용어표.
3. **번역** — 문단 단위(PDF) 또는 태그 자리표시를 둔 단위(EPUB). 긴 문서는 용어표를 공유하며 나눠서.
4. **다시 만들기** — PDF는 원본 쪽 틀 위의 HTML을 Chromium과 KaTeX로 조판, EPUB은 번역문을 원본 태그 안에 되돌려 넣음.
5. **검수** — 자동 검사 후 에이전트가 쪽을 렌더링해 직접 확인.

번역은 모델이, 추출·조판·조립·검사는 함께 든 스크립트가 맡습니다.

## 시험

`python3 tests/run_tests.py`가 모든 사례를 원본에서 다시 만들고 오류 0을 요구합니다.

| 사례 | 원문 → 번역 | 결과 |
|---|---|---|
| JOSS 논문 4쪽, 라벨 있는 그림 | 영어 → 한국어 | 오류 0 |
| JOSS 논문 1쪽 | 영어 → 일본어 | 오류 0 |
| JOSS 논문 1쪽 | 영어 → 아랍어(오른쪽에서 왼쪽) | 오류 0 |
| 표지·도표·각주·표·목차가 있는 예제 책 | 영어 → 한국어·스페인어·아랍어 | 오류 0, 구조 검사·epubcheck 통과 |

이 밖에 긴 논문(DeepSeek-R1 22쪽, 수식이 많은 Normalizing Flows)과 실제 EPUB 세 권(Moby-Dick, Children's Literature, Accessible EPUB 3)으로도 시험했습니다. 자세한 내용과 한계: [tests/RESULTS.md](tests/RESULTS.md)

## 한계

- **PDF는 완성된 쪽 형식입니다.** 원본 파일을 직접 고치지 않고 원본 쪽 틀 위에 글을 다시 조판합니다. 줄바꿈과 때로는 쪽 나눔이 달라지고, 3단이나 포스터 같은 레이아웃은 영역별 손작업이 필요하며, 입력 양식과 접근성 태그는 옮겨지지 않습니다.
- **EPUB의 쪽 나눔**은 읽기 프로그램과 글자 크기에 따라 다릅니다. DRM이 걸린 책은 처리하지 않습니다.
- **검사는 구조를 볼 뿐 뜻을 보지는 못합니다.** 빠진 문단, 바뀐 숫자, 번역 안 된 글은 찾지만 오역은 못 찾습니다. 의료·법률·안전·금융 문서는 꼭 직접 검토하세요.
- 스크립트 메시지는 지금 한국어입니다. 스킬 설명서에 뜻이 적혀 있어 다른 언어 사용자의 에이전트도 읽을 수 있습니다.

## 기여

작고 공유할 수 있는 예제를 붙인 문제 제보가 가장 도움이 됩니다. 새 언어 시험, 레이아웃 예외, 스크립트 메시지 번역도 환영합니다. 공유 저작물, 공개 라이선스 문서, 본인 문서만 써 주세요. [CONTRIBUTING.md](CONTRIBUTING.md) 참고.

## 라이선스

프로젝트 코드와 설명서는 [MIT](LICENSE). KaTeX는 자체 [MIT 라이선스](skills/pdf-translate/assets/katex/LICENSE)를, 시험 자료는 각자의 라이선스를 따릅니다. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), 개인정보: [PRIVACY.md](PRIVACY.md)
