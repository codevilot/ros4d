#include <cstdlib>
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/byte_multi_array.hpp>
#include <unistd.h>
#include <fstream>
#include <algorithm>
#include <cstring>
using M=std_msgs::msg::ByteMultiArray;
long long now(){return std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();}
void stats(){
 std::ifstream f("/proc/self/smaps_rollup");std::string s;
 while(getline(f,s))if(s.find("Pss:")==0)std::cout<<s<<" ";
 std::cout<<"cpu_ms="<<clock()*1000./CLOCKS_PER_SEC<<std::endl;
}
int main(int argc,char**argv){
 rclcpp::init(0,nullptr);
 bool tx=argc>1;
 auto n=std::make_shared<rclcpp::Node>(tx?"bench_tx":"bench_rx");
 auto q = std::getenv("ROS4D_TEST_RELIABLE") ? rclcpp::QoS(100).reliable() : rclcpp::QoS(1).best_effort();
 if(tx){
 auto p=n->create_publisher<M>("bench_bytes",q);
 for(int i=0;i<100&&!p->get_subscription_count();i++)usleep(50000);
 if(!p->get_subscription_count())return 2;
 M m;m.data.resize(std::stoul(argv[1]));
 if(m.data.size()<8)return 3;
 auto start=std::chrono::steady_clock::now();
 for(int i=0;i<100;i++){
 std::this_thread::sleep_until(start+std::chrono::microseconds(i*33333));
 auto t=now();memcpy(m.data.data(),&t,8);p->publish(m);
 }
 usleep(150000);std::cout<<"tx ";stats();
 }else{
 std::vector<double> d;
 auto sub=n->create_subscription<M>("bench_bytes",q,[&](M::ConstSharedPtr m){
 if(m->data.size()<8)return;
 long long t;memcpy(&t,m->data.data(),8);d.push_back((now()-t)/1e3);
 });
 rclcpp::executors::SingleThreadedExecutor e;e.add_node(n);
 auto end=now()+11000000000LL;
 while(d.size()<100&&now()<end&&rclcpp::ok())e.spin_once(std::chrono::milliseconds(100));
 if(d.empty())return 4;
 std::sort(d.begin(),d.end());
 std::cout<<"rx "<<d.size()<<" p50_us="<<d[d.size()/2]<<" p95_us="<<d[(d.size()*95-1)/100]<<" ";stats();
 }
 rclcpp::shutdown();
}
