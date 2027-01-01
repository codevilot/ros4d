#include <rclcpp/rclcpp.hpp>
#include <ros4d_examples/msg/reading.hpp>
#include <atomic>
#include <thread>
using namespace std::chrono_literals;
using Reading = ros4d_examples::msg::Reading;

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("probe");
  auto start = node->declare_parameter<int64_t>("start", 40);
  if (start < 0 || start > 1000000 ||
      !node->set_parameter(rclcpp::Parameter("start", start + 1)).successful ||
      node->get_parameter("start").as_int() != start + 1) return 2;

  rclcpp::executors::MultiThreadedExecutor executor(rclcpp::ExecutorOptions(), 2);
  auto group = node->create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive);
  auto pub = node->create_publisher<Reading>("reading", 10);
  std::atomic<bool> received{false};
  std::atomic<bool> passed{false};
  std::thread::id sender;
  std::atomic<bool> sending{false};
  auto sub = node->create_subscription<Reading>("reading", 10, [&](Reading::ConstSharedPtr msg) {
    if (sending && msg->value == start + 1 && sender != std::this_thread::get_id())
      received = true;
  });
  auto timer = node->create_wall_timer(100ms, [&] {
    if (!pub->get_subscription_count() || sending) return;
    sender = std::this_thread::get_id();
    sending = true;
    Reading msg;
    msg.value = start + 1;
    pub->publish(msg);
    // The subscriber must run on the other worker before this callback returns.
    for (int i = 0; i < 200 && !received; ++i) std::this_thread::sleep_for(10ms);
    passed = received.load();
    if (passed) std::cout << "PASS start=" << start << " Reading=" << msg.value << " workers=2\n";
    executor.cancel();
  }, group);
  auto timeout = node->create_wall_timer(8s, [&] { executor.cancel(); });
  executor.add_node(node);
  executor.spin();
  rclcpp::shutdown();
  return passed ? 0 : 1;
}
