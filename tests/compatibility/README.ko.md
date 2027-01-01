# ROS4D와 ROS 2 Jazzy 실행 호환성 조사

아래 표는 이름 변경 전 버전의 기록이다. 근거 로그는 로컬 생성 파일로 Git에서 제외한다.

2026-12-30에 Linux amd64 개발 PC의 /opt/ros/jazzy 설치와 현재 portable 디렉터리를 비교했다. 호스트에는 Desktop 및 추가 패키지가 있다. ros-core 또는 ros-base 공식 이미지의 기본 제공 목록을 뜻하지 않는다. portable은 두 DDS, Python 및 예제를 포함한 개발 번들이다. 단일 앱 배포 압축본의 구성은 더 작다. 기본 번들은 수정하지 않았다.

## 같은 기능의 비교 결과

| 작업 | 호스트 Jazzy | 현재 ross | 확인 근거 |
|---|---|---|---|
| demo_nodes_cpp talker_listener_launch.py | 수신 확인 | 패키지 인덱스는 있지만 launch 파일과 노드가 빠짐 | compare.log |
| composition_demo_launch.py 파일 경로 직접 실행 | 수신 확인 | Python rosgraph_msgs 모듈 누락 | compare.log |
| 공식 CLI가 component_container에 composition::Talker 로드 | 성공 | ament 컴포넌트 리소스 누락 | compare.log |
| robot_state_publisher와 단일 링크 URDF | Robot initialized | 실행 파일만 복사하면 동적 라이브러리 로딩 실패 | robot.log |
| Launch에서 Python 메시지 모듈 import | 검사한 11개 모듈 성공 | 검사한 11개 중 rclpy, launch_ros.actions, launch_ros.descriptions만 성공 | inventory.log |
| 외부 ros2 CLI로 ross 노드의 use_sim_time 조회와 Lifecycle 전환 | 외부 CLI 사용 | 두 DDS에서 configure, activate, deactivate, cleanup 성공 | compare.log, fast-extended.log |

Fast DDS에서 짧은 탐색은 Node not found였다. 탐색 4초, 전체 제한 7초에서도 시간 초과가 났고 탐색 4초, 명령당 제한 18초에서 성공했다. 18초는 제한값이다. 원인을 DDS 자체로 확정하지 않았다. 테스트는 모두 localhost이며 다른 장비 간 네트워크는 검증하지 않았다. compare.log의 124는 시간 제한이다. 계속 실행되는 공식 예제는 종료 전 I heard 로그로 수신을 판정했다.

## 필요한 파일을 임시로 더했을 때

| 추가 조합 | du -sb 증가량 | 확인한 범위 |
|---|---:|---|
| launch 파일 + talker/listener 실행 파일 + 실제 노드 라이브러리 | 644,793 B | 패키지 이름으로 launch 실행 후 수신 |
| 위 구성에 composition 인덱스 + Talker/Listener 라이브러리 | 556,922 B | 외부 ros2 component load로 두 컴포넌트 로드 후 수신 |
| 원본 번들에 robot_state_publisher, 노드 라이브러리, KDL, URDF 파서와 pluginlib 리소스 | 2,029,262 B | 최소 URDF 초기화 |

overlay.log와 robot.log 참조. 각 크기는 이 예제와 이 플랫폼에서의 관측값이며 전체 패키지 용량이 아니다. 두 번째 실험은 ComposableNodeContainer를 사용하는 Python Launch 문제까지 해결한 것은 아니다. robot_state_publisher의 실제 관절 입력 및 TF 출력까지 검사하지 않았다. ldd로 실행 파일만 검사하면 동적 로딩 실패를 놓친다.

## 기능별 해석

- CLI는 run, launch, freeze, context, use만 있다. node/topic/param/service/action/interface/doctor/bag/component/lifecycle 등의 진단 및 조작 명령을 자체 제공하지 않는다. 기존 ROS CLI를 별도 설치한 PC에서 통신하는 방식은 가능하다. 이번에는 파라미터 조회, 컴포넌트 로드, Lifecycle만 실측했다.
- ross run은 app 안의 파일명으로 실행한다. ros2 run PACKAGE EXECUTABLE과 동일한 패키지 탐색기는 없다. 노드 실행 파일, share, ament 인덱스, 동적 플러그인, 설정 파일과 의존 라이브러리를 함께 포장해야 한다.
- 설치된 Jazzy의 C++ typesupport_cpp 라이브러리 41개 중 이름 기준 15개가 공통이다. ros4d_examples는 별도다. nav_msgs, trajectory_msgs, diagnostic_msgs, visualization_msgs, vision_msgs 등은 누락됐다. 개수는 API 지원률이 아니다. control_msgs는 이 호스트에도 없어 비교 대상에서 제외했다.
- C++ sensor_msgs와 geometry_msgs가 있어도 Python 패키지는 별도다. rclpy가 import된다는 것만으로 임의의 Python 노드 실행을 보장하지 않는다.
- rosbag2 녹화/재생, RViz2, rqt, colcon 개발 환경은 번들에 없다. Nav2, MoveIt, GPU 및 하드웨어 드라이버는 실험하지 않았다.
- 원본 Launch, freeze, 개별 앱 번들은 지원 범위가 다르다. freeze는 변환 시 인자 및 조건을 확정한다. 일반 노드, TimerAction, 특정 대상의 시작/종료 이벤트 및 재시작은 테스트했다. OpaqueFunction, 복잡한 Include, 이벤트 콜백, OnProcessIO/OnShutdown은 원본 Launch가 필요하며 외부 모듈도 준비해야 한다.
- 조사 중 ComposableNodeContainer 로딩 실패 직후 자식 컨테이너 프로세스가 남은 사례가 있었다. 해당 테스트 프로세스를 종료했고 이후 실험에는 프로세스 그룹 정리를 적용했다. 제품 런처의 실패 시 정리 동작은 별도 검증이 필요하다.

## 재현

저장소 루트에서 실행한다. ROS 2 Jazzy Desktop 개발 환경과 portable 번들이 필요하다. 사용 중인 도메인 83, 84, 85, 88과 충돌하지 않는 환경에서 실행한다. 실패를 확인하기 위한 테스트도 포함한다.

```bash
SPIN=1 AUDIT_TIMEOUT=6 ./tests/compatibility/check.sh compare
SIDES='' KINDS=fast SPIN=4 AUDIT_TIMEOUT=18 ./tests/compatibility/check.sh compare
./tests/compatibility/check.sh inventory
./tests/compatibility/check.sh overlay
AUDIT_TIMEOUT=3 ./tests/compatibility/check.sh robot
```

참고 자료는 ROS 2 Jazzy의 [CLI 튜토리얼](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Tutorials/Beginner-CLI-Tools.rst), [컴포넌트 구성](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Tutorials/Intermediate/Composition.rst), [Launch 이벤트 처리](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Tutorials/Intermediate/Launch/Using-Event-Handlers.rst), [Launch 액션 목록](https://github.com/ros2/launch/blob/jazzy/launch/launch/actions/__init__.py), [rosbag2](https://github.com/ros2/rosbag2/blob/jazzy/README.md)다.
