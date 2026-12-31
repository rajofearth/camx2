// Research-only native projected visual token extraction with official b13855 C API.
// No upstream source copied, only public header interoperability. No language decoding.
#include "llama.h"
#include "mtmd.h"
#include <iostream>
#include <fstream>
#include <sstream>
#include <chrono>
#include <vector>
#include <cmath>
#include <stdexcept>
#include <memory>
#include <filesystem>
using Clock=std::chrono::steady_clock;
double elapsed(Clock::time_point t){return std::chrono::duration<double>(Clock::now()-t).count();}
int main(int argc,char** argv){
 try{
    if(argc!=5) throw std::runtime_error("usage: LM GGUF mmproj GGUF manifest.tsv output-directory");
    auto libs=(std::filesystem::absolute(argv[0]).parent_path()/"llama-b13855").string();ggml_backend_load_all_from_path(libs.c_str());llama_backend_init();
    auto t=Clock::now();auto lp=llama_model_default_params();lp.n_gpu_layers=0;lp.vocab_only=false;
    auto* mod=llama_model_load_from_file(argv[1],lp);if(!mod)throw std::runtime_error("model metadata/vocab load failed");
    auto par=mtmd_context_params_default();par.use_gpu=false;par.device=ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_CPU);if(!par.device)throw std::runtime_error("CPU backend unavailable");par.warmup=false;par.n_threads=2;par.print_timings=false;
    auto* mt=mtmd_init_from_file(argv[2],mod,par);if(!mt||!mtmd_support_vision(mt))throw std::runtime_error("vision projector init failed");
    int dim=llama_model_n_embd_inp(mod);if(dim<64||dim>8192)throw std::runtime_error("bad vision embedding dims");
    auto conf=mtmd_get_video_config(mt,320,180,4,4.0f);
    std::cout<<"init_s "<<elapsed(t)<<" dim "<<dim<<" native_video_template "<<int(conf.tmpl)<<" preferred_fps "<<conf.fps<<std::endl;
    std::ifstream in(argv[3]);std::string line;
    while(std::getline(in,line)){
        if(line.empty())continue;
        std::istringstream ss(line);std::string id,path;int nx=0,ny=0,count=0;
        if(!(ss>>id>>path>>nx>>ny>>count)||count!=4||nx!=320||ny!=180)throw std::runtime_error("manifest row");
        if(id.find_first_not_of("0123456789")!=std::string::npos)throw std::runtime_error("bad row id");
        t=Clock::now();std::ifstream f(path,std::ios::binary);
        std::vector<unsigned char> buf(size_t(nx)*ny*3*count);
        if(!f.read(reinterpret_cast<char*>(buf.data()),buf.size()))throw std::runtime_error("raw video frame mismatch");
        if(f.peek()!=EOF)throw std::runtime_error("raw video trailing bytes");
        std::vector<mtmd::bitmap_ptr> owned;std::vector<const mtmd_bitmap*> bitmaps;std::string prompt;
        const char* marker=mtmd_default_marker();
        for(int i=0;i<count;i++){
            auto* b=mtmd_bitmap_init(nx,ny,buf.data()+size_t(i)*nx*ny*3);if(!b)throw std::runtime_error("bitmap init");
            mtmd_bitmap_set_mergeable(b,true);mtmd_bitmap_set_is_video(b,true);
            owned.emplace_back(b);bitmaps.push_back(b);prompt+=marker;
        }
        mtmd::input_chunks_ptr chunks(mtmd_input_chunks_init());mtmd_input_text txt{prompt.c_str(),prompt.size(),false,false};
        if(mtmd_tokenize(mt,chunks.get(),&txt,bitmaps.data(),bitmaps.size())!=0)throw std::runtime_error("paired tokenize failed");
        std::vector<float> pooled;std::vector<size_t> tokens;
        for(size_t i=0;i<mtmd_input_chunks_size(chunks.get());i++){
            auto* ch=mtmd_input_chunks_get(chunks.get(),i);auto type=mtmd_input_chunk_get_type(ch);
            if(type!=MTMD_INPUT_CHUNK_TYPE_IMAGE)continue;
            auto n=mtmd_input_chunk_get_n_tokens(ch);if(!n||n>4096)throw std::runtime_error("unexpected visual length");
            if(mtmd_encode_chunk(mt,ch)!=0)throw std::runtime_error("native projection failed");
            const float* em=mtmd_get_output_embd(mt);if(!em)throw std::runtime_error("missing projected tokens");
            std::vector<double> accum(dim,0.);
            for(size_t r=0;r<n;r++)for(int j=0;j<dim;j++){float v=em[r*dim+j];if(!std::isfinite(v))throw std::runtime_error("nonfinite token");accum[j]+=v;}
            for(int j=0;j<dim;j++)pooled.push_back(float(accum[j]/n));
            tokens.push_back(n);
        }
        if(tokens.size()!=2)throw std::runtime_error("expected two true temporal paired chunks; got "+std::to_string(tokens.size()));
        auto output=std::filesystem::path(argv[4])/(id+".f32");
        std::ofstream w(output,std::ios::binary);w.write(reinterpret_cast<const char*>(pooled.data()),pooled.size()*sizeof(float));if(!w)throw std::runtime_error("output write failed");
        std::cout<<"row "<<id<<" chunks "<<tokens.size()<<" tokens "<<tokens[0]<<" "<<tokens[1]<<" wall_s "<<elapsed(t)<<std::endl;
    }
    mtmd_free(mt);llama_model_free(mod);llama_backend_free();return 0;
 }catch(const std::exception&s){std::cerr<<"error: "<<s.what()<<std::endl;return 1;}
}
