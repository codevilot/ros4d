# ROS4D

[English](README.md)
[English quickstart](docs/quickstart.md) · [기존 패키지 배포](docs/ko/pack.md)


Ubuntu 24.04 x86-64에서 ROS 2 Jazzy C++ 노드와 실행에 필요한 라이브러리를 묶는다. 대상 호스트에 ROS 전체를 설치하지 않고도 번들에 포함한 노드를 실행할 수 있다. Cyclone DDS와 Fast DDS를 지원한다.

현재 0.1.0은 개발자 프리뷰다. 원격 apt 저장소와 공개 릴리스는 없다.

## 처음 설치하기

Ubuntu 24.04 amd64에서 저장소 읽기 권한이 있는 계정으로 인증한다. 이미 gh에 로그인했다면 인증 단계는 생략한다.

```bash
sudo apt update && sudo apt install git gh
gh auth login --hostname github.com --git-protocol https --web
git -c credential.helper= -c 'credential.helper=!gh auth git-credential' clone https://github.com/codevilot/ros4d.git
cd ros4d
```

**빌드 없이 실행**하려면 새로 복제한 저장소에서 [비공개 프리릴리스](https://github.com/codevilot/ros4d/releases/tag/v0.1.0)의 서명된 로컬 APT 저장소를 등록한다. 새 버전마다 다시 등록해야 한다. [오프라인 로봇 설치 방법](docs/install.md#install-a-prebuilt-release)

```bash
git switch --detach v0.1.0
./cmake/packaging/get-release.sh apt
sudo apt install ros4d ros4d-examples
ros4d run ros4d_examples probe --rmw cyclone
```

**소스에서 빌드**하려면 main 브랜치에서 아래 명령을 실행한다.

```bash
./cmake/packaging/install-build-deps.sh
export RUSTUP_TOOLCHAIN=1.90.0
```

의존성 설치 스크립트는 빌드 PC에 Jazzy Desktop과 빌드 도구를 설치한다. `--dry-run`으로 먼저 확인할 수 있다. [설치 상세 안내](docs/install.md)

## 로컬에서 시작하기

빌드 머신에는 Jazzy 개발 환경과 [빌드 도구](docs/ko/build.md)가 필요하다. 저장소 루트에서 실행한다.

```bash
cmake -S . -B build/release
cmake --build build/release --parallel 3
build/release/portable/ros4d --version
build/release/portable/ros4d run ros4d_examples probe --domain 86
build/release/portable/ros4d launch ros4d_examples demo.launch.py --rmw fast --domain 86
```

첫 예제가 성공하면 `PASS start=40 Reading=41 workers=2`가 출력된다. 기본 탐색 범위는 localhost다.

## 설치 구성 선택

standard 빌드 후 `build/release/install-ros4d --dry-run`으로 영어 메뉴와 예상 용량을 확인한다. C++ 런타임은 기본 포함된다. DDS, Launch용 Python, 예제 포함 여부를 선택할 수 있다.

- `build/release/install-ros4d`는 선택한 DEB를 build/release/custom/에 생성한다.
- `build/release/install-ros4d --install`은 선택 후 이 컴퓨터에서 APT 설치를 진행한다.
- `build/release/install-ros4d --dds fast --launch bundled --examples -o build/robot.deb`는 메뉴 없이 패키지를 생성한다. 대상에 복사한 뒤 `sudo apt install ./robot.deb`로 설치한다.

이미 생성된 DEB의 구성은 고정된다. 기존 파일은 덮어쓰지 않는다. ros4d-custom은 다른 ROS4D 프로필 및 별도 예제 패키지와 함께 설치할 수 없다.

## 무엇을 복사해야 하나요?

| 빌드 결과 | 용도 |
|---|---|
| `build/release/runtime/` | 예제를 제외한 독립 실행 번들 |
| `build/release/examples/` | 런타임 위에 추가할 예제와 테스트 데이터 |
| `build/release/portable/` | 두 디렉터리를 합친 개발 및 통합 테스트용 번들 |

파일을 옮길 때는 `cp -a` 또는 tar로 디렉터리 구조와 심볼릭 링크를 보존한다. 실행기 하나만 복사하면 노드와 DDS 라이브러리를 찾을 수 없다.

## 검증과 패키징

```bash
ctest --test-dir build/release --output-on-failure
(cd build/release && cpack -G DEB)
python3 tests/deb.py build/release 0.1.0
```

마지막 명령은 호스트 패키지를 변경하지 않고 임시 디렉터리에서 두 DEB를 검증한다. `ros4d`에는 런타임이 들어가고 `ros4d-examples`에는 동일 버전의 런타임을 사용하는 예제들이 들어간다.

| 패키지 | 역할 |
|---|---|
| `ros4d` | 기본 런타임과 Launch용 Python |
| `ros4d-lean` | 호스트 Python 3.12를 사용하는 런타임 |
| `ros4d-minimal` | 통신 벤치마크 전용 |
| `ros4d-examples` | 같은 버전의 기본 또는 lean 런타임에 추가하는 예제 |

세 런타임은 같은 파일 경로를 사용하므로 동시에 설치할 수 없다. 설치 전 위 표에서 하나를 선택한다.

## 실행 명령

기본 명령은 `ros4d`다. DEB 설치 후 로그인 셸에서 `/etc/profile.d/ros4d.sh`를 읽을 때 기존 `ros2`가 없으면 대체 명령 경로를 PATH 끝에 추가한다. 서비스와 비로그인 셸에서는 `ros4d`를 직접 사용한다.

`ros4d run PACKAGE EXECUTABLE`은 번들의 `ros/lib` 또는 `launch/lib`에 등록된 실행 파일을 찾는다. 대체 `ros2`도 같은 명령 집합을 제공한다. ROS CLI 전체와 개발 SDK는 포함하지 않는다.

- [빌드 프로필과 테스트](docs/ko/build.md)
- [도메인과 Launch 설정](docs/ko/launch.md)
- [지원 범위와 한계](docs/ko/compatibility.md)
- [변경 사항](docs/ko/CHANGELOG.md)
- [공개 전 확인 목록](docs/ko/release.md)

## 패키지 조회와 이전 버전 호환성

`ros4d pkg list`로 번들에 등록된 패키지를 확인하고 `ros4d pkg executables 패키지명`으로 실행 파일을 조회한다. 이전 명령어 `rosd`도 사용할 수 있다.

ROS4D 소스는 [Apache-2.0](LICENSE)을 적용한다. 외부 라이브러리와 사용자의 패키지는 각자의 라이선스를 따른다.


## 여러 앱에서 런타임 공유하기

대상 장비에 같은 버전의 ROS4D와 선택한 DDS를 한 번 설치한 뒤 앱 디렉터리만 옮긴다. 이전 빌드는 버전 번호가 같아도 `--bundle`을 지원하지 않을 수 있다.

```bash
ros4d pack ./install --shared --dds cyclone -o robot-app
ros4d --bundle robot-app check
ros4d --bundle robot-app run my_robot controller
```

시스템에 등록되지 않은 라이브러리는 `--bundle robot-app --lib-dir /opt/vendor/lib`처럼 경로를 지정한다. 실행 중 로드하는 플러그인은 패키징할 때 `--require-lib libvendor.so`로 선언한다. 검사는 미선언 플러그인이나 ABI 호환성까지 보장하지 않는다. [상세 사용법](docs/pack.md#share-a-runtime)
