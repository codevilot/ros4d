# 실행 계획을 Python 없이 배포하기

빌드 머신에서는 standard 번들의 ROS Jazzy Launch 엔진을 사용한다. 신뢰하는 파일만 변환한다. Python 파일과 치환 명령은 빌드 머신에서 실행될 수 있다.

```bash
export ROS4D_SOURCE="$PWD/build/release/portable"
# 개발 중 실행 계획만 만들기
"$ROS4D_SOURCE/ros4d" freeze demo.ros4d examples/ros4d_examples/demo.launch.py start:=50
"$ROS4D_SOURCE/ros4d" launch demo.ros4d --domain 86 --rmw cyclone

# 단일 DDS, 실행 계획과 필요한 노드만 포함하는 압축본 생성
./cmake/packaging/pack-plan.sh robot.tar.gz examples/ros4d_examples/pair.launch.xml
# Fast DDS를 선택할 때는 ROS4D_RMW=fast를 지정한다.
mkdir robot
tar -C robot -xzf robot.tar.gz
(cd robot && ./ros4d launch start.ros4d --domain 86)
```

대상은 Linux x86-64 환경이며 run-plan은 Rust 실행기를 사용한다. 실행 계획은 디렉터리 전체가 한 단위다. 각 노드의 argv와 ROS 파라미터 YAML을 저장하므로 비밀값과 빌드 머신의 경로가 포함되지 않았는지 배포 전에 확인한다. 도메인은 실행 시 바꿀 수 있다. launch 인자와 조건은 빌드 시 확정되며 변경하려면 다시 변환한다.

- 일반 Node, DeclareLaunchArgument, TimerAction, 대상 노드가 명시된 OnProcessStart와 OnProcessExit, 노드의 on_exit 목록, respawn과 지연 및 횟수 설정을 지원한다. 실행 파일은 번들 app 아래에 있어야 한다. 해당 ROS 패키지와 실행 파일 인덱스가 빌드 머신의 번들에 등록되어 있어야 한다.
- 시작 이벤트는 프로세스를 띄운 시점이며 구독 준비 완료를 보장하지 않는다. 종료 이벤트는 종료 코드와 무관하게 처리한다. 이벤트에서 실행할 노드 목록은 변환 시 확정한다. 재시작하는 노드에 연결한 핸들러, 와일드카드, Python 콜백, 복잡한 Include, 동적 조건에는 원본 Launch를 사용한다. 지연 실행은 단조 시계와 시그널 대기를 사용하며 실시간 스케줄링을 보장하지 않는다.
- cmake/packaging/pack-plan.sh는 선택한 노드, 공통 ROS 라이브러리, 시스템 라이브러리, 단일 RMW를 복사한다. 설정 및 외부 리소스, 동적 플러그인을 자동으로 찾지 않는다.
- `ctest --test-dir build/release -R "launch|plan"`으로 동적 Launch와 변환한 실행 계획을 검증한다.

## Cyclone DDS 설정 전환

```bash
"$ROS4D_SOURCE/ros4d" context add robot-a --dds-config examples/configs/robot-a.xml
"$ROS4D_SOURCE/ros4d" use robot-a
"$ROS4D_SOURCE/ros4d" run probe
"$ROS4D_SOURCE/ros4d" launch ros4d_examples demo.launch.py --tag bench
"$ROS4D_SOURCE/ros4d" run probe --dds-xml '<CycloneDDS><Domain Id="86"><Discovery><Tag>robot-a</Tag></Discovery></Domain></CycloneDDS>'
"$ROS4D_SOURCE/ros4d" run probe --no-dds-config --domain 87
```

- 파일 경로는 등록 시 절대 경로로 저장하고 실행할 때마다 읽는다. 이미 실행 중인 노드는 재시작해야 한다. XML 문자열은 프로파일에 직접 저장하므로 비밀값은 넣지 않는다.
- 숫자 Domain Id 하나가 있으면 자동으로 선택한다. 여러 항목은 --domain으로 고른다. any 또는 태그 단독은 기본 108을 사용한다. --tag는 Cyclone Discovery Tag 설정으로 교체하며 다른 XML과 합치지 않는다. 상대 노드도 Domain과 Tag가 같아야 한다. Tag는 인증 수단이 아니다.
- run, launch, context add에서 --dds-config, --dds-xml, --tag, --no-dds-config 중 하나를 사용한다. 기본 탐색은 localhost다. 장비 간에는 --discovery subnet 또는 --discovery system_default를 명시하고 DDS 인터페이스 설정을 확인한다.
- 외부 CYCLONEDDS_URI는 자동 상속하지 않는다. Fast DDS에는 Cyclone 설정을 적용할 수 없다. 등록된 Cyclone 프로파일에서 Fast DDS로 일시 전환할 때는 --no-dds-config --rmw fast를 사용한다.
- 빌드 시 libtinyxml2-dev가 필요하다. XML 구조와 Id는 런처가 검사하며 DDS 항목은 Cyclone이 시작할 때 검증한다.

## 이벤트 테스트와 동적 Python

```bash
"$ROS4D_SOURCE/ros4d" freeze events.ros4d examples/ros4d_examples/events.launch.py
"$ROS4D_SOURCE/ros4d" launch events.ros4d --domain 86
ROSS_READING=81 "$ROS4D_SOURCE/ros4d" launch ros4d_examples dynamic.launch.py --domain 86
```

이벤트 예제는 0.4초 지연 후 첫 노드를 시작하고, 시작 이벤트로 두 번째 노드를 띄운다. 첫 노드가 종료되면 0.3초 뒤 세 번째 노드가 시작되고, 0.2초 간격으로 한 번 재시작한다. 변환 시 trusted Python만 사용한다. generate_launch_description에서 직접 조회한 값은 변환 시 고정된다.

동적 예제는 TimerAction에서 OpaqueFunction을 실행해 대상 머신의 ROSS_READING 값을 읽는다. 원본 파일 실행에는 lean의 경우 호스트 /usr/bin/python3.12가 필요하며 standard는 번들 인터프리터를 사용한다. 새 빌드는 순수 Python 소스를 launch.zip으로 압축하고 네이티브 모듈은 별도로 로드한다. 외부 Python 의존성은 별도 패키징이 필요하다.
