# 기존 C++ 노드 배포

Ubuntu 24.04 amd64에서 Jazzy로 빌드한 신뢰할 수 있는 워크스페이스를 사용한다. 패키징에는 빌드 머신의 /usr/bin/python3과 binutils가 필요하다. 대상 머신에는 번들 전체를 복사한다.

저장소 루트에서 시작하는 예시다. 실제 프로젝트에서는 install 경로를 해당 워크스페이스의 경로로 교체한다.

```bash
cmake -S . -B build/release
cmake --build build/release --parallel 3
source /opt/ros/jazzy/setup.bash
colcon build --base-paths examples/ros4d_examples --cmake-args -DCMAKE_BUILD_TYPE=Release
build/release/portable/ros4d pack ./install --dds cyclone -o build/robot
build/robot/ros4d run ros4d_examples probe --rmw cyclone
build/robot/ros4d launch ros4d_examples demo.launch.py --rmw cyclone
tar -C build/robot -czf build/robot.tar.gz .
```

Fast DDS만 넣고 Launch를 생략하려면 다음 명령을 쓴다.

```bash
build/release/portable/ros4d pack ./install --dds fast --no-launch -o build/robot-fast
build/robot-fast/ros4d run ros4d_examples probe --rmw fast
```

- 기본 출력은 ./ros4d-bundle이다. 기존 경로를 덮어쓰지 않는다. 다른 DDS를 쓰려면 원래 빌드에서 새로 묶는다.
- standard는 Launch용 Python을 포함한다. lean에서 Launch를 사용하려면 대상에 Python 3.12가 필요하다. minimal은 pack을 지원하지 않는다.
- isolated와 merged 설치 모두 lib/패키지명 아래의 ELF 실행 파일, lib 바로 아래의 공유 라이브러리, ament 인덱스, 패키지 share 자료를 수집한다. 파일 심볼릭 링크는 실제 내용을 복사한다. 같은 이름의 실행 파일이나 라이브러리는 충돌한다.
- 설치 트리 전체를 대상으로 한다. 설정 파일, 개인 경로와 인증 정보가 들어가지 않았는지 확인한다. 개발용 CMake 파일과 환경 설정 훅 일부는 제외한다.
- 외부 라이브러리는 자동 수집하지 않는다. 누락된 DT_NEEDED 항목이 있으면 해당 라이브러리를 워크스페이스 lib에 설치하고 다시 묶는다. ABI, RPATH, dlopen 플러그인, 장치 접근은 실제 대상에서 따로 확인한다. Python 노드는 지원하지 않는다.
- 성공 시 probe는 PASS start=40 Reading=41 workers=2를 출력한다. Launch 기본값은 start=42다. 대상에서 기존 컨텍스트가 다른 DDS를 지정했다면 --rmw를 명시한다.

## 0.1.0 로컬 실측

Ubuntu 24.04 amd64, Jazzy, standard에서 ros4d_examples 하나를 Release로 빌드했다. CMake가 설치한 fixtures를 사용했다. 아래는 du -sb로 측정한 디렉터리 크기다. MB는 1,000,000바이트다.

| DDS | Launch 포함 | --no-launch |
|---|---:|---:|
| Cyclone DDS | 44.07 MB | 29.04 MB |
| Fast DDS | 54.22 MB | 39.18 MB |

네 디렉터리 모두 빈 Docker 컨테이너에서 probe를 실행했다. Launch 포함 구성은 demo.launch.py도 실행했다. 같은 조건으로 확인하려면 저장소 루트에서 `python3 tests/measure-bundles.py build/release --scratch`을 실행한다. 이 테스트는 ros4d_examples 전용이다.
