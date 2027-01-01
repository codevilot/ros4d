# 빌드 및 로컬 검증

검증 환경은 Ubuntu 24.04 amd64, ROS 2 Jazzy, Python 3.12다. ROS 설치 경로는 `-DROS_PREFIX=/opt/ros/jazzy`로 지정할 수 있다. 다른 배포판이나 CPU 아키텍처에는 라이브러리 목록과 동적 로더 검토가 필요하다.

기본 도구는 CMake 3.20 이상, C++17 컴파일러, Rust와 Cargo (CI 기준 1.90.0), libtinyxml2-dev, binutils의 readelf, dpkg와 dpkg-deb, Git이다. 전체 검증에는 rustfmt와 Clippy가 필요하다. 예제를 빌드할 때는 ament_cmake, rosidl_default_generators, rclcpp, std_msgs, demo_nodes_cpp, examples_rclcpp_minimal_timer, intra_process_demo, action_tutorials_cpp, lifecycle이 필요하다.

Jazzy의 두 RMW, TF2, 컴포넌트, Launch, launch_ros, launch_xml, launch_yaml, ros2launch와 시스템 Python의 lark, packaging, PyYAML을 사용한다. 실제 포함 파일은 `cmake/packaging/manifests/*.libs`와 `cmake/packaging/assemble.py`에서 확인한다. Cargo는 Cargo.lock에 지정된 libc 크레이트를 사용한다.

## 프로필

| ROS4D_PROFILE | 포함 범위 |
|---|---|
| standard | 두 DDS, C++ 실행 환경, TF2 및 컴포넌트 도구, Launch용 Python 3.12 일부 |
| lean | standard와 같은 노드와 Launch, 호스트의 /usr/bin/python3.12 사용 |
| minimal | 두 DDS로 Pub/Sub을 측정하기 위한 bench와 필수 라이브러리만 포함하는 실험용 구성 |

```bash
cmake -S . -B build/runtime -DROS4D_EXAMPLES=OFF
cmake --build build/runtime
ctest --test-dir build/runtime --output-on-failure

cmake -S . -B build/lean -DROS4D_PROFILE=lean -DROS4D_EXAMPLES=OFF
cmake --build build/lean
```

기본 설정에서 예제는 별도 컴포넌트로 빌드한다. OFF로 설정하면 standard와 lean 빌드에서 벤치마크 및 예제 컴파일 단계도 빠진다. minimal에서는 별도 예제 컴포넌트를 생성하지 않는다. 프로필별 빌드 디렉터리를 분리한다. 생성한 디렉터리에는 사용자 파일을 저장하지 않는다. 다시 빌드하면 스테이징 디렉터리가 교체된다.

## 전체 검증

```bash
python3 tests/verify.py build/check-01
```

새 디렉터리에서 Rust 형식 및 정적 분석, 셸 구문, CMake 빌드, CTest, DEB 구성과 압축 해제, TF 통신, 예제 Launch, 로컬 벤치마크를 순서대로 수행한다. 캐시가 있으면 `CARGO_NET_OFFLINE=true`로 Cargo의 네트워크 접근을 끌 수 있다. 검증 도메인 73~76, 82, 86, 87, 89, 92, 93, 108은 다른 테스트와 겹치지 않게 한다. 실로봇 연결은 필요하지 않다.

`tests/benchmarks/measure.py`의 기본값은 로컬 호스트다. Docker 비교는 별도 선택 사항이다. `tests/benchmarks/measure-size.sh`는 Cyclone DDS 소스를 내려받아 재빌드하는 독립 실험이며 기본 검증에는 포함되지 않는다.


## 반복 패키징과 업그레이드 검증

```bash
CARGO_NET_OFFLINE=true python3 tests/verify.py build/check-02 --matrix
```

`--matrix`를 지정하면 같은 출력 디렉터리 아래에 lean과 minimal도 빌드한다.

검증 도구는 임시 루트와 별도 dpkg 데이터베이스에서 패키지를 설치하고 지운다. 시스템 데이터베이스를 수정하지 않는다. lean에서 실제 Python 설치는 호스트에 의존한다.

각 프로필은 두 번 패키징해 SHA-256을 비교한다. `SOURCE_DATE_EPOCH`를 지정하지 않으면 검증 도구가 Cargo.toml의 수정 시각을 사용한다. 이 검사는 같은 빌드 환경에서의 반복 패키징을 검증한다. 서로 다른 시스템과 입력 파일로 만든 바이너리의 일치까지 보장하지 않는다.

스테이징에 사용하는 `.ros4d-previous`가 남아 있으면 이전 작업이 중단된 상태일 수 있다. 해당 디렉터리를 보존하고 새 빌드 디렉터리에서 재시도한다.

## 외부 파일 출처 확인

```bash
python3 cmake/packaging/inventory.py build/release build/inventory
```

빌드 머신의 Debian 패키지 데이터베이스와 설치 파일이 그대로 남아 있을 때 실행한다. 기본 ROS 경로를 바꿨다면 같은 `--ros-prefix`를 지정한다. 출력은 새 디렉터리여야 한다.

- `files.csv`는 실제 런타임과 예제 파일을 설치 원본과 바이트 단위로 대조한다. ZIP은 내부 항목 기준으로 기록하며 심볼릭 링크는 제외한다.
- `copyright/`는 일치한 패키지의 로컬 Debian 고지 파일을 모은다.
- 패키지 열이 비어 있는 행은 직접 생성한 실행 파일, 메시지 타입 지원, 인덱스 등이다. 출처를 식별하지 못한 외부 파일도 여기에 포함될 수 있다.

이 목록은 정적으로 링크한 코드의 모든 구성 요소를 식별하지 않는다. 프로젝트 라이선스와 외부 코드의 배포 조건은 별도 검토가 필요하다.

## 호스트 라이브러리 없이 실행하기

```bash
python3 tests/scratch.py build/release/portable
```

이 선택 검사는 로컬 Docker 데몬에 임시 빈 이미지를 만든다. 네트워크가 없는 비루트 컨테이너에 standard 개발 번들만 읽기 전용으로 연결한다. 두 DDS에서 직접 실행과 Python Launch가 모두 예상한 probe 출력을 내는지 확인한다. 이미지 레지스트리를 사용하지 않으며 검사 후 임시 이미지를 제거한다.

일반적인 ELF 프로그램의 인터프리터는 절대 경로로 지정된다. 빈 컨테이너에는 그 경로가 없을 수 있다. ROS4D는 app에 있는 실행 가능한 ELF 파일 이름과 일치하는 명령에 Jazzy의 launch-prefix와 launch-prefix-filter를 적용해 번들 로더를 사용한다. 명시적인 사용자 prefix가 있으면 사용자 설정을 우선한다. 따라서 사용자 prefix로 외부 도구를 실행할 경우에는 해당 도구와 로더가 따로 필요하다.

## 통신 테스트 해석

portable 테스트는 두 DDS에서 100개 메시지가 모두 도착하는지 검사한다. 이 검사에는 ROS4D_TEST_RELIABLE=1을 지정해 Reliable과 깊이 100을 사용한다. 별도 성능 측정인 tests/benchmarks/measure.py는 기존 Best Effort와 깊이 1을 유지한다. 이 설정에서 수신 개수는 시스템 부하에 영향을 받을 수 있다. interop 테스트는 같은 PC에 설치된 Jazzy와 번들의 서비스 클라이언트 및 서버 역할을 교대한다.

## 배포 전 점검

소스 저장소에서 아래 명령을 실행한다. 로봇 번들에 진단 도구를 복사할 필요가 없다.

```bash
python3 tests/dependencies.py --doctor build/release/portable
# Docker와 로컬 ubuntu:24.04 이미지가 있는 경우
bash tests/network.sh build/release/portable --jazzy
# tests/verify.py로 생성한 목록 확인
python3 tests/notices.py build/check-01/inventory
```

첫 명령은 단일 DDS를 포함한 독립 번들에서도 동작한다. 노드를 실행하지 않고 실행 권한, 로더, DDS 플러그인, ELF 의존성과 런타임 파일 목록이 있으면 해당 목록을 검사한다. 공유 앱은 `ros4d --bundle DIR check`를 사용한다.

두 번째 명령은 `--jazzy`를 지정하면 호스트의 `/opt/ros/jazzy`를 읽기 전용으로 연결해 기존 Jazzy 노드와 양방향으로 통신한다. 또한 격리된 컨테이너 두 개에서 각 DDS의 서비스 호출을 검사한다. 실제 장비 간 네트워크와 방화벽은 별도로 검증해야 한다. 세 번째 명령은 누락된 Debian 저작권 고지와 미분류 파일을 찾는다. 공개 전에는 생성된 파일과 정적 링크 의존성도 검토한다.

같은 파일 시스템, 예제, 도구 버전에서 이전 빌드의 측정값과 비교한다. DDS와 Launch 조합 네 가지 중 하나라도 커지면 실패한다.

```bash
python3 tests/measure-bundles.py build/previous > build/baseline.txt
python3 tests/measure-bundles.py build/release --baseline build/baseline.txt
```
