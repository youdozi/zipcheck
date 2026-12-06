# zipcheck

배포·납품 ZIP의 파일 목록을 검사하는 Python CLI입니다. Python 3.9 이상에서 저장소 루트에서 바로 실행할 수 있습니다. Python 표준 라이브러리만 사용합니다.

```sh
python3 -m zipcheck --help
python3 -m zipcheck dist/release.zip
python3 -m zipcheck dist/release.zip --require README.md --require app/config.example.json
python3 -m zipcheck dist/release.zip --against dist/previous.zip
```

- ZIP 내부 경로를 `/`로 나눠 대소문자를 구분합니다. 깊이에 관계없이 정확히 `.env` 또는 `.git`인 경로 구성 요소가 있으면 위반입니다. `.env.example`, `.env.local`, `.gitignore`는 이름만으로 위반에 해당하지 않습니다.
- `--require`는 여러 번 지정할 수 있습니다. `app/config.example.json`처럼 ZIP 내부의 상대 파일 경로를 입력합니다. 입력과 ZIP 항목의 맨 앞 `./`는 무시하며, Windows 드라이브 접두사가 있는 입력은 인수 오류입니다. 일반 파일만 요건을 충족합니다. 디렉터리 표시나 Unix 특수 파일 유형이 없는 항목은 Unix 유형 비트가 생략되어도 일반 파일로 취급합니다. 같은 필수 경로에 일반 파일과 디렉터리 항목이 모두 있으면 위반입니다.
- `--against`는 기준 ZIP에 비해 추가된 경로를 `added`, 삭제된 경로를 `removed`로 표준 출력에 표시합니다. 선행 `./`와 디렉터리의 끝 `/`를 포함해 ZIP 목록에 기록된 이름 그대로 비교합니다. 경로별 중복 항목과 같은 경로의 내용 변경은 비교에 영향을 주지 않습니다. 금지 경로와 필수 파일은 검사 대상 ZIP에만 적용합니다.
- 출력은 경로순으로 정렬하며 비교에서는 추가 경로를 먼저 표시합니다. 경로를 따옴표로 감싸고 제어 문자와 비ASCII 문자를 이스케이프합니다. 검사 결과에 위반이나 비교 차이가 없으면 아무것도 출력하지 않습니다.

| 종료 코드 | 의미 |
| --- | --- |
| `0` | 위반 없음. 비교 차이만 있는 경우도 포함합니다. |
| `1` | 위반 발견. 표준 오류에 경로와 이유를 표시합니다. 비교를 요청했다면 차이도 함께 출력합니다. |
| `2` | CLI 인수 오류. |
| `3` | 대상 또는 기준 ZIP의 목록을 읽을 수 없음. 표준 오류에 문제가 있는 ZIP 경로와 오류를 표시하고 검사를 중단합니다. |

ZIP의 목록과 파일 유형 속성만 확인합니다. 항목을 추출하거나 본문을 열지 않으므로 항목 내용의 무결성은 검사 범위 밖입니다.

## 테스트

```sh
python3 -m unittest discover -s tests -v
```

## 라이선스

[MIT 라이선스](LICENSE)로 배포합니다.
