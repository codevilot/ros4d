# 변경 기록

## 0.1.0

ROS4D 첫 버전은 Ubuntu 24.04 amd64와 ROS 2 Jazzy를 대상으로 한다.

- C++ 노드를 실행하고 Cyclone DDS와 Fast DDS 중 하나를 선택할 수 있다.
- `rosd pack`으로 colcon 설치 트리를 묶고 `--no-launch`로 Launch와 Python을 제외할 수 있다.
- 도메인과 탐색 설정을 컨텍스트로 저장하고 Launch 파일을 실행 계획으로 변환할 수 있다.
- 런타임과 예제를 별도 DEB로 제공한다. 커스텀 메시지, 서비스, 액션, TF2 및 빈 컨테이너에서의 실행을 검증하는 테스트를 포함한다.
