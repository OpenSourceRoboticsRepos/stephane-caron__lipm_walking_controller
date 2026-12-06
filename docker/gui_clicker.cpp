// Headless stand-in for the RViz mc_rtc panel: connects to the mc_rtc GUI server of the
// running LIPMWalking controller and presses "Start standing" then "Start walking".
#include <mc_control/ControllerClient.h>
#include <chrono>
#include <iostream>
#include <mutex>
#include <set>
#include <thread>

struct Clicker : public mc_control::ControllerClient
{
  Clicker(const std::string & sub, const std::string & push) : mc_control::ControllerClient(sub, push, 0) { start(); }
  void category(const std::vector<std::string> &, const std::string &) override {}
  void label(const mc_control::ElementId &, const std::string &) override {}
  void button(const mc_control::ElementId & id) override
  {
    std::lock_guard<std::mutex> l(m);
    buttons.insert(id.name);
  }
  void started() override
  {
    std::lock_guard<std::mutex> l(m);
    buttons.clear();
  }
  bool has(const std::string & n)
  {
    std::lock_guard<std::mutex> l(m);
    return buttons.count(n) > 0;
  }
  std::mutex m;
  std::set<std::string> buttons;
};

int main(int argc, char ** argv)
{
  std::string base = argc > 1 ? argv[1] : "/tmp/mc_rtc";
  double timeout = argc > 2 ? std::stod(argv[2]) : 300.;
  Clicker c("ipc://" + base + "_pub.ipc", "ipc://" + base + "_rep.ipc");
  const char * seq[] = {"Start standing", "Start walking"};
  auto t0 = std::chrono::steady_clock::now();
  for(auto name : seq)
  {
    while(!c.has(name))
    {
      std::this_thread::sleep_for(std::chrono::milliseconds(200));
      if(std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() > timeout)
      {
        std::cout << "[clicker] TIMEOUT waiting for button '" << name << "'" << std::endl;
        return 1;
      }
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(500));
    c.send_request({{"Walking", "Main"}, name});
    std::cout << "[clicker] pressed '" << name << "' after "
              << std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() << " s" << std::endl;
    std::this_thread::sleep_for(std::chrono::seconds(2));
  }
  return 0;
}
