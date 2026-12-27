<!--
사용자 요청으로 배너를 주석 처리했습니다. 명시적인 요청 없이 표시·교체하지 마세요.
![Project banner](assets/Styxis-banner3.png)
-->

# Vero MCP Marketplace

MCP 플러그인을 등록하고 검증된 소스로 설치하는 Claude Code·Codex 배포 카탈로그입니다. 각 제품 저장소가 MCP 서버·도구·권한·런타임 테스트를 관리합니다.

## Plugins

| Plugin | 기능 | 설정·문서 |
| --- | --- | --- |
| Truthound Local | 승인된 로컬 CSV·Parquet의 결측·중복 검사, 프로파일링, 개인정보 표본 탐지 | [공식 MCP 안내](https://www.truthound-docs.tech/guides/mcp/) |
| Truthound Core | 명시적 검증·프로파일링·PII 및 드리프트·마스킹·스키마 작업. MCP 지원 범위는 부분적입니다 | [Core 설치·권한](https://www.truthound-docs.tech/guides/mcp/#core-installation) |
| Gargli | AI 코딩 에이전트의 QA 엔진. 구현한 화면과 동작을 시안·기획과 대조하고, 에이전트의 수정 결과를 같은 기준으로 다시 검수합니다 | [QA 설정·도구](https://github.com/seadonggyun4/Gargli/blob/main/docs/mcp.md) |

<!-- MCP release maintenance: Always update the Vero MCP Local/Core plugin pins and locks, synchronize English/Korean installation docs, pass required CI, publish, and verify actual client updates. Vero MCP is the sole user-facing installation entry point, including Claude Desktop bundle links. MCP 변경 후 플러그인 반영·한영 문서 정리·검증·배포·실제 업데이트 설치를 모두 완료한다. -->

## Install

사용할 클라이언트에 Vero MCP 마켓플레이스를 한 번 등록한 뒤, 아래 설치 명령 중 원하는 제품의 한 줄만 실행하세요. [English installation guide](docs/install.en.md)

카탈로그 이름이 변경된 기존 사용자도 위 저장소를 새로 등록한 뒤 사용 중인 플러그인을 설치하세요. 동일한 MCP가 두 번 연결되지 않도록 기존 설치 항목을 확인하고, 제품별 데이터 승인·프로젝트 설정을 보존하세요.

### Claude Code

Git 하위 디렉터리 플러그인을 지원하는 Claude Code와 Git이 필요합니다. Truthound는 `uv`와 Python 3.11–3.13을 사용합니다.

```bash
claude plugin marketplace add seadonggyun4/vero-mcp
claude plugin install truthound@vero-mcp
# 또는
claude plugin install truthound-core@vero-mcp
```

### Codex

```bash
codex plugin marketplace add seadonggyun4/vero-mcp
codex plugin add truthound@vero-mcp
# 또는
codex plugin add truthound-core@vero-mcp
# 프로젝트 QA용
codex plugin add gargli@vero-mcp
```

Codex CLI의 plugin marketplace 명령을 지원하는 버전이 필요합니다. 설치 검증은 Claude Code 2.1.196, Codex CLI 0.141.0에서 수행합니다. 기존 카탈로그는 Claude의 `claude plugin marketplace update vero-mcp`, Codex의 `codex plugin marketplace upgrade vero-mcp`으로 갱신합니다.

Gargli는 Git, uv, Python 3.11 이상이 필요합니다. 설치 후 `gargli-setup`에서 검토한 프로젝트의 `gargli.json`을 선택하고 연결을 갱신하세요. 설정에는 테스트 명령과 작업 범위가 들어 있습니다. 대화에서 `gargli_register`(체크리스트 등록), `gargli_submit`(검수), `gargli_status`(결과 조회)를 사용할 수 있습니다.

Codex에서 Gargli를 업데이트하려면 `codex plugin marketplace upgrade vero-mcp` 다음에 `codex plugin add gargli@vero-mcp`을 실행하세요. 0.12.0은 한 제출에서 상태를 나눠 수집하고 서비스별 배포 응답과 키보드 조작 결과를 확인합니다. 화면과 인쇄 PDF에는 독립적인 픽셀 기준을 설정할 수 있습니다. 운영자가 검토한 배포 Chromium 검사기에도 같은 필수 design ID를 연결할 수 있습니다. HTML 시안·접근성 컨트롤 동작 비교와 수정 근거 전달도 지원합니다. 디자인 비교에는 Playwright와 Chromium 준비가 필요합니다. [시안 검사 설정](https://github.com/seadonggyun4/Gargli/blob/main/docs/mcp.md#enable-chromium-design-comparisons) `gargli_status({"preflight":true})`로 항목별 준비 상태와 남은 예산을 조회할 수 있습니다. 이 조회는 검사기를 실행하지 않습니다. [빌드와 배포 연결](https://github.com/seadonggyun4/Gargli/blob/main/docs/qa.md#record-the-source-used-by-a-deployment) · [로컬 Docker Compose 검수](https://github.com/seadonggyun4/Gargli/blob/main/docs/compose.md) · [사전 점검](https://github.com/seadonggyun4/Gargli/blob/main/docs/qa.md#inspect-readiness-before-submission)

Truthound는 카탈로그 갱신 후 이미 사용하는 프로파일만 업데이트하세요. Claude Code는 `claude plugin update truthound@vero-mcp` 또는 `claude plugin update truthound-core@vero-mcp`, Codex는 `codex plugin add truthound@vero-mcp` 또는 `codex plugin add truthound-core@vero-mcp`을 실행합니다. 클라이언트를 재시작하거나 재연결한 뒤 설치 버전·도구 목록·승인된 합성 파일 호출을 확인합니다. 기존 데이터 권한은 유지합니다.

Truthound 설치 후 해당 프로파일의 setup 스킬에서 접근할 디렉터리를 명시적으로 승인합니다. **설치만으로 데이터 접근 권한이 부여되지는 않습니다.** 개인정보 검사는 표본 기반이며 누락 가능성이 있습니다. Core의 작업공간·운영자 승인 저장소·민감 결과 접근은 각각 별도 승인 항목이며 변경 뒤 재연결해야 합니다. 자세한 권한·기능·제한은 제품 문서에서 관리합니다.

### Claude Desktop 일반 채팅

Claude Code 플러그인과 별도 설치입니다. [Truthound 3.3.4 릴리스](https://github.com/seadonggyun4/Truthound/releases/tag/v3.3.4)에서 Local은 `truthound-3.3.4.mcpb`, Core는 `truthound-3.3.4-core.mcpb`를 받아 Desktop으로 열고, 계속 유지할 데이터 폴더만 승인하세요. 두 확장은 서로 다른 ID와 아이콘을 사용해 함께 설치할 수 있습니다. 업데이트 뒤 Desktop을 재시작하고 도구 목록과 승인한 합성 파일 호출을 확인하세요. 기존 Codex·Claude Code 설치를 제거하지 않습니다.

Gargli는 [0.12.0 Desktop 확장](https://github.com/seadonggyun4/Gargli/releases/download/v0.12.0/gargli-0.12.0.mcpb)을 열고 검토한 `gargli.json` 파일 하나를 선택하세요. macOS와 Python 3.11 이상이 필요합니다. 코드 수정은 에이전트의 별도 편집 도구가 담당합니다.

## Repository scope

- `.claude-plugin/marketplace.json`: Claude용 제품 설명과 설치 소스.
- `.agents/plugins/marketplace.json`: 같은 고정 소스를 사용하는 Codex 카탈로그.
- `release.json`: 플러그인별 버전, 고정 소스 커밋과 파일 해시.
- `scripts/`: 카탈로그·릴리스 일치와 원격 플러그인 manifest 검증.
- `docs/releasing.md`: 플러그인 추가·업데이트 절차.

설치 카탈로그는 Vero MCP에서 관리합니다. 플러그인 코드와 테스트는 각 제품 저장소에 있습니다.

## Verify

```bash
./scripts/validate.sh
```

모든 등록 항목의 고정 소스를 가져와 두 카탈로그의 소스 일치, 클라이언트별 manifest 이름·버전·MCP 설정과 기록된 파일 해시를 검사합니다. `desktop_asset`이 있는 항목은 공개 MCPB의 해시·제한된 파일 목록·소스 일치도 검사합니다. 제품 서버는 실행하지 않습니다. 오프라인 검사는 `python3 scripts/validate_metadata.py`로 실행할 수 있습니다.

[플러그인 추가·업데이트](docs/releasing.md) · [보안 제보](SECURITY.md) · [변경 기록](CHANGELOG.md)

## License

카탈로그와 배포 도구는 Apache-2.0입니다. 각 제품은 해당 저장소의 라이선스를 따릅니다.
