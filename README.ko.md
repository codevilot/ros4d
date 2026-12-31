# ROS4D
[English quickstart](docs/quickstart.md) · [기존 패키지 배포](docs/pack.md)


Ubuntu 24.04 x86-64에서 ROS 2 Jazzy C++ 노드와 실행에 필요한 라이브러리를 묶는다. 대상 호스트에 ROS 전체를 설치하지 않고도 번들에 포함한 노드를 실행할 수 있다. Cyclone DDS와 Fast DDS를 지원한다.

현재 0.1.0은 개발자 프리뷰다. 원격 apt 저장소와 공개 릴리스는 없다.

## 로컬에서 시작하기

빌드 머신에는 Jazzy 개발 환경과 [빌드 도구](docs/build.md)가 필요하다. 저장소 루트에서 실행한다.

```bash
cmake -S . -B build/release
cmake --build build/release --parallel 3
build/release/portable/ros4d --version
build/release/portable/ros4d run ros4d_examples probe --domain 86
build/release/portable/ros4d launch ros4d_examples demo.launch.py --rmw fast --domain 86
```

첫 예제가 성공하면 `PASS start=40 Reading=41 workers=2`가 출력된다. 기본 탐색 범위는 localhost다.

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

- [빌드 프로필과 테스트](docs/build.md)
- [도메인과 Launch 설정](docs/launch.md)
- [지원 범위와 한계](docs/compatibility.md)
- [변경 사항](CHANGELOG.md)
- [공개 전 확인 목록](docs/release.md)

## 패키지 조회와 이전 버전 호환성

`ros4d pkg list`로 번들에 등록된 패키지를 확인하고 `ros4d pkg executables 패키지명`으로 실행 파일을 조회한다. 이전 명령어 `rosd`도 사용할 수 있다.

ROS4D 소스는 [Apache-2.0](LICENSE)을 적용한다. 외부 라이브러리와 사용자의 패키지는 각자의 라이선스를 따른다.
