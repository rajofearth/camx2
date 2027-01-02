#include "skyvision-src/src/models/marlin/temporal_prompt.hpp"
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
int main(int argc,char**argv){
 using namespace marlin_temporal;
 if(argc<2)return 2;
 std::string mode=argv[1];
 if(mode=="prompt"){
  if(argc<5)return 2;
  int patch=std::stoi(argv[2]),per=std::stoi(argv[3]);std::vector<double> t;
  for(int i=4;i<argc;++i)t.push_back(std::stod(argv[i]));
  std::cout<<visual_blocks(centers(t,patch),per);
 }else if(mode=="positions"){
  if(argc<7)return 2;
  int pad=std::stoi(argv[2]),groups=std::stoi(argv[3]),h=std::stoi(argv[4]),w=std::stoi(argv[5]);std::vector<int>ids;
  for(int i=6;i<argc;++i)ids.push_back(std::stoi(argv[i]));
  auto p=positions(ids,pad,groups,h,w);
  for(auto x:p.axes)std::cout<<x<<" ";std::cout<<"\n";
  for(auto x:p.visual_positions)std::cout<<x<<" ";std::cout<<"\n"<<p.delta<<"\n";
  for(int step=0;step<3;++step){auto v=continuation((int)ids.size()+step,p.delta);for(auto x:v)std::cout<<x<<" ";std::cout<<"\n";}
 }else return 2;
}
