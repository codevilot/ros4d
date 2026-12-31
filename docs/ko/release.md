# 공개 전 확인 목록

## 소스 공개

- [ ] 루트 LICENSE는 Apache-2.0이다. 공개 전 소유권과 기여 권한을 확인한다.
- [ ] CPack의 유지관리자 연락처를 확인한다. 비공개 보안 신고 경로를 준비한다.
- [ ] 새 체크아웃에서 .github/workflows/checks.yml의 두 작업을 검증한다. 이 워크플로는 게시 작업을 포함하지 않는다.
- [ ] 소스 목록에 생성물, 장치 설정, 사내 경로와 비밀 정보가 없는지 검토한다.

## 바이너리 배포

- [ ] 새 디렉터리에서 python3 tests/verify.py build/qa-release --matrix를 실행한다.
- [ ] build/qa-release/inventory/files.csv의 미확인 파일과 정적 링크 의존성, Python 모듈, 사용자 워크스페이스의 출처를 검토한다. debian.cdx.json은 Debian 패키지와 일치한 항목만 담은 부분 목록이다.
- [ ] 외부 라이브러리별 고지와 배포 조건을 검토하고 실제 배포물에 반영한다.
- [ ] 두 DDS에서 Launch 포함 및 제외 번들을 각각 만들고 tests/scratch.py로 확인한다.
- [ ] 배포 대상별 크기, 해시, 버전과 지원 범위를 기록한다. 압축 파일과 설치 트리의 크기는 별도로 표시한다.
