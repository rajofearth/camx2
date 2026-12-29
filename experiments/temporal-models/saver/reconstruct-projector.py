"""Reconstruct SAVER-0.8B's missing projector, from exact pinned source tensor bytes.
Uses official llama.cpp 4ce0974e GGUF writer/map; official Qwen3VL split and
merger tensor conventions. No external or substituted vision checkpoint.
"""
import hashlib,json,math,os,re,struct,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path('llama-convert/gguf-py').resolve()))
import gguf
cfg=json.load(open('base-config.json')); processor=json.load(open('base-processor_config.json'))['image_processor'];vision=cfg['vision_config']; text=cfg['text_config']
index=json.load(open('safetensors-index.json'));header=open('model-header.bin','rb').read();header_len=struct.unpack_from('<Q',header)[0];assert index==json.loads(header[8:8+header_len])
start=2013345408;end=2214531200;absolute_start=header_len+8+start;absolute_end=header_len+8+end-1
meta=open('vision-range-http.txt').read().lower();assert f'content-range: bytes {absolute_start}-{absolute_end}/2214602192' in meta, 'wrong range response';assert '673d3c12122854cdaad794f9ce18a76281c83db44828f35fe82c1c155e7255c3' in meta, 'pinned source object digest missing from redirect metadata'
path=Path('vision-range.bin');assert path.stat().st_size==end-start
source=np.memmap(path,dtype='uint8',mode='r')
keys={k:v for k,v in index.items() if k.startswith('model.language_model.visual.')};assert len(keys)==153
assert sum(v['data_offsets'][1]-v['data_offsets'][0] for v in keys.values()) == end-start
ranges=sorted(v['data_offsets'] for v in keys.values());assert ranges[0][0]==start and ranges[-1][1]==end and all(a[1]==b[0] for a,b in zip(ranges,ranges[1:]))
writer=gguf.GGUFWriter('saver-mmproj-f16.gguf',gguf.MODEL_ARCH_NAMES[gguf.MODEL_ARCH.MMPROJ]);writer.add_type(gguf.GGUFType.MMPROJ);writer.add_name('SAVER 0.8B exact-source vision projector');writer.add_basename('SAVER');writer.add_size_label('0.8B');writer.add_source_repo_url('https://huggingface.co/lmsdss/SAVER-0.8B/tree/68e282c481d87fc11e689419a36d97a15d921d89');writer.add_file_type(gguf.LlamaFileType.MOSTLY_F16);writer.add_quantization_version(gguf.GGML_QUANT_VERSION);writer.add_clip_has_vision_encoder(True);writer.add_vision_projection_dim(text['hidden_size']);writer.add_vision_image_size(int(math.sqrt(vision['num_position_embeddings'])*vision['patch_size']));writer.add_vision_patch_size(vision['patch_size']);writer.add_vision_embedding_length(vision['hidden_size']);writer.add_vision_feed_forward_length(vision['intermediate_size']);writer.add_vision_block_count(vision['depth']);writer.add_vision_head_count(vision['num_heads']);writer.add_vision_image_mean(processor['image_mean']);writer.add_vision_image_std(processor['image_std']);writer.add_clip_projector_type(gguf.VisionProjectorType.QWEN3VL);writer.add_vision_use_gelu(True);writer.add_vision_spatial_merge_size(vision['spatial_merge_size']);writer.add_vision_attention_layernorm_eps(text['rms_norm_eps']);writer.add_vision_is_deepstack_layers([i in vision['deepstack_visual_indexes'] for i in range(vision['depth'])]);
mapper=gguf.get_tensor_name_map(gguf.MODEL_ARCH.MMPROJ,vision['depth']);maplog=[]
def add(original,name,data):
 assert np.all(np.isfinite(data)),name
 # Match official converter's f32 rules for 1D biases/norms and position embedding.
 use_f32=(data.ndim<=1 or name.endswith('_norm.weight') or name=='v.position_embd.weight' or (not name.endswith('.weight') and not name.startswith('v.patch_embd.weight')))
 data=np.ascontiguousarray(data,dtype=np.float32 if use_f32 else np.float16)
 assert np.all(np.isfinite(data)) and np.any(data!=0),name
 writer.add_tensor(name,data);maplog.append({'source':original,'target':name,'shape':list(data.shape),'dtype':str(data.dtype),'sha256':hashlib.sha256(data).hexdigest()})
for original,t in keys.items():
 a,b=t['data_offsets'];assert t['dtype']=='BF16' and b-a==2*math.prod(t['shape']);bits=np.frombuffer(source[a-start:b-start],dtype='<u2').astype(np.uint32);data=(bits<<16).view(np.float32).reshape(t['shape'])
 # Original checkpoint has a nested language_model prefix ignored by the generic exporter. Canonicalize only name; data from source range is unchanged.
 name=original.removeprefix('model.language_model.')
 if name=='visual.patch_embed.proj.weight':
  assert data.shape[2]==2;add(original,'v.patch_embd.weight',data[:,:,0,...]);add(original,'v.patch_embd.weight.1',data[:,:,1,...]);continue
 if name=='visual.patch_embed.proj.bias':new='v.patch_embd.bias'
 elif name.startswith('visual.merger.linear_fc1.'):new='mm.0.'+name.split('.')[-1]
 elif name.startswith('visual.merger.linear_fc2.'):new='mm.2.'+name.split('.')[-1]
 elif name.startswith('visual.merger.norm.'):new='v.post_ln.'+name.split('.')[-1]
 else:new=mapper.get_name(name,try_suffixes=('.weight','.bias'))
 if not new:raise ValueError('unmapped '+name)
 add(original,new,data)
assert len(maplog)==154 and len(set(r['target'] for r in maplog))==154
writer.write_header_to_file();writer.write_kv_data_to_file();writer.write_tensors_to_file();writer.close()
reader=gguf.GGUFReader('saver-mmproj-f16.gguf');assert len(reader.tensors)==154
for t in reader.tensors:
 rec=next(r for r in maplog if r['target']==t.name);assert list(t.shape)==list(reversed(rec['shape']));assert hashlib.sha256(t.data).hexdigest()==rec['sha256'],t.name
json.dump({'source_revision':'68e282c481d87fc11e689419a36d97a15d921d89','source_object_sha256':'673d3c12122854cdaad794f9ce18a76281c83db44828f35fe82c1c155e7255c3','source_range_bytes':end-start,'source_range_sha256':hashlib.sha256(source).hexdigest(),'source_tensors':153,'gguf_tensors':154,'llama_commit':'4ce0974e706b419540b3b3e94d08210963761654','tensor_map':maplog},open('projector-provenance.json','w'),indent=2)
print('PASS: 153 exact-source visual tensors -> 154 verified GGUF tensors, no substitution. All tensor payload hashes match after GGUF readback.')
