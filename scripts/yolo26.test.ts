import test from "node:test";
import assert from "node:assert/strict";
import * as ort from "onnxruntime-node";
import sharp from "sharp";
import { preprocess } from "../app/api/detect/_lib/preprocess";
import { postprocessYolo26 } from "../app/api/detect/_lib/postprocess";
import { modelAvailable } from "../app/lib/local-runtime";
import { cocoClassName } from "../app/lib/coco";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
test("YOLO26 letterbox geometry and RGB normalization for non-square synthetic image", async()=>{
 const image=await sharp({create:{width:800,height:400,channels:3,background:{r:220,g:180,b:40}}}).png().toBuffer();
 const p=await preprocess(image,"yolo26");
 assert.deepEqual(p.tensor.dims,[1,3,640,640]);assert.deepEqual(p.image.letterbox,{left:0,top:160,scaledWidth:640,scaledHeight:320});
 const data=p.tensor.data as Float32Array;
 assert.ok(Math.abs(data[0]-114/255)<1e-6);assert.ok(Math.abs(data[320*640+320]-220/255)<1e-6);
 const yolo11=await preprocess(image,"yolo");assert.deepEqual(yolo11.image.letterbox,p.image.letterbox);assert.deepEqual(yolo11.tensor.data,p.tensor.data);
});
test("end-to-end decode uses xyxy and removes letterbox without second NMS",()=>{
 const arr=new Float32Array(1800);
 arr.set([80,200,320,400,.8,67],0); // overlap same class retained as end-to-end choices
 arr.set([82,202,318,398,.7,67],6);
 arr.set([-100,0,-5,80,.9,67],12); // entirely padded/outside
 arr.set([80,200,320,400,.8,80],18); // class invalid
 arr.set([80,200,320,400,.8,67.5],24); // fractional class
 arr.set([80,200,320,400,1.2,67],30);
 arr.set([80,200,320,400,.1,67],36);
 const image={origWidth:800,origHeight:400,inputWidth:640,inputHeight:640,letterbox:{left:0,top:160,scaledWidth:640,scaledHeight:320}};
 const out=postprocessYolo26(new ort.Tensor("float32",arr,[1,300,6]),image);
 assert.equal(out.length,2);assert.deepEqual([out[0].x1,out[0].y1,out[0].x2,out[0].y2],[100,50,400,300]);
 assert.equal(cocoClassName(67,"yolo26"),cocoClassName(67,"yolo"));
 assert.throws(()=>postprocessYolo26(new ort.Tensor("float32",new Float32Array(84*8400),[1,84,8400]),image),/contract/);
});
test("optional artifact missing or same-length corrupted model fails readiness",async()=>{
 const root=await mkdtemp(join(tmpdir(),"camx2-yolo26-check-"));const previous=process.env.CAMX2_MODEL_DIR;
 try{process.env.CAMX2_MODEL_DIR=root;assert.equal(await modelAvailable("yolo26n.onnx"),false);
 await writeFile(join(root,"yolo26n.onnx"),Buffer.alloc(9941957));assert.equal(await modelAvailable("yolo26n.onnx"),false);}
 finally{if(previous===undefined)delete process.env.CAMX2_MODEL_DIR;else process.env.CAMX2_MODEL_DIR=previous;await rm(root,{recursive:true,force:true});}
});
