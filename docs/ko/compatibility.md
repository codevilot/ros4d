# 지원 범위

- ROS 2 Jazzy의 C++ API와 메시지 라이브러리를 사용한다. 기존 코드도 대상 ABI와 타입 지원 라이브러리가 맞아야 한다.
- Cyclone DDS와 Fast DDS 각각에서 Pub/Sub, 서비스, 액션, TF2 통신을 검증한다. 두 구현 사이의 상호 운용성이나 다른 OS와의 통신을 보장하지 않는다.
- 사용자 정의 메시지와 파라미터, 다중 스레드 실행은 ros4d_examples의 probe로 검증한다. 외부 메시지 패키지를 자동으로 수집하지 않는다.
- 컴포넌트 컨테이너와 Lifecycle 예제는 기본 테스트에서 기동을 확인한다. 임의의 플러그인 로드와 전체 Lifecycle 전환은 별도 검증이 필요하다.
- 동적 Python Launch에는 Launch용 Python 환경이 필요하다. 범용 rclpy, RViz, rosbag, topic 및 node CLI는 제공하지 않는다.
- 새로운 실행 파일은 app 아래에 배치하고 관련 메시지, 플러그인, 설정, 공유 라이브러리를 추가한다. 패키지 검색에는 ament 인덱스와 lib 아래의 패키지별 실행 파일 링크가 필요하다.
- 설정은 ~/.config 아래 ros4d, rosd, ross 순서로 처음 발견한 디렉터리를 사용한다. 기존 .rosd, .ross 실행 계획도 읽는다. 새 예제는 .ros4d를 사용한다. 예전 ross_smoke 패키지명을 참조하는 Launch 파일은 ros4d_examples로 변경해야 한다.
- 빌드 머신의 라이브러리 버전과 경로에 따라 결과가 달라질 수 있다. 공개 전 외부 라이브러리별 재배포 고지와 출처 확인이 남아 있다.
