# ROS Jazzy / Linux amd64 크기 실험

결과 로그와 sizes.csv는 로컬에서 생성하며 Git에 포함하지 않는다. 프로젝트 루트에서 ./tests/benchmarks/measure-size.sh 를 실행한다. 기존 portable/의 C++ 구성과 새로 빌드한 Pub/Sub 및 Service/Action 구성을 사용한다. 빌드에 필요한 도구는 프로젝트 README.md와 curl, binutils, CMake다. Cyclone DDS 0.10.5 소스의 체크섬을 확인한 후 임시 경로에서 빌드한다. 테스트는 localhost 도메인 91, 108, 89, 86을 사용한다. 같은 도메인의 다른 테스트는 피한다.

- sizes.csv는 du -sb와 tar -czf로 측정한 바이트 수다. 디렉터리와 심볼릭 링크를 포함하며 블록 할당량과 다르다.
- min은 bench 하나, core는 Service 및 Action 공식 예제 4개를 추가한다. cpp는 portable에서 fast와 launch를 뺀 전체 C++ 예제다.
- original은 배포판 원본, noshm은 MinSizeRel/LTO/strip 및 SHM 제외, local은 추가로 OpenSSL과 DDS Security를 제외했다. 두 재빌드 모두 미사용 libtinyxml2와 libacl을 뺐다. noshm은 보안 지원으로 빌드했지만 보안 플러그인 및 인증 자료를 패키징하거나 보안 통신을 검증하지 않았다.
- local-Os는 local의 bench만 -Os -flto 및 사용하지 않는 섹션 제거 옵션으로 교체했다. local 계열은 격리된 실험 전용이다. 기존 배포 번들은 수정하지 않는다.
- bench.log는 min 4개 변형에서 각 크기당 100건, 약 30Hz, localhost 프로세스 2개, Best Effort 깊이 1, 1회 측정이다. PSS 단위는 KiB, 지연은 마이크로초다. sizeopt는 local-Os와 같다.
- extra.log는 core-local에서 Service, Action을 확인하고 cpp-local에서 TF2와 사용자 정의 메시지, 파라미터, 두 실행 스레드를 확인한 기록이다. Lifecycle과 Component Container는 기동만 확인했다.
