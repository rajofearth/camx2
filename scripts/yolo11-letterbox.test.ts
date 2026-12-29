import test from 'node:test';
import assert from 'node:assert/strict';
import * as ort from 'onnxruntime-node';
import sharp from 'sharp';
import { preprocess } from '../app/api/detect/_lib/preprocess';
import { postprocessYolo } from '../app/api/detect/_lib/postprocess';

// Actual YOLO11 raw output layout: [1, 4 + 80, anchors], class scores per channel.
function output(boxes: { cx:number; cy:number; w:number; h:number; classId:number; score:number }[]) {
  const count = boxes.length;
  const data = new Float32Array(84 * count);
  boxes.forEach((b,i) => {
    data[i]=b.cx; data[count+i]=b.cy; data[count*2+i]=b.w; data[count*3+i]=b.h;
    data[(4+b.classId)*count+i]=b.score;
  });
  return new ort.Tensor('float32',data,[1,84,count]);
}
for (const [width,height] of [[640,360],[360,640],[640,640],[803,401]]) {
  test(`YOLO11 preserves ${width}×${height} aspect and maps boxes to source`, async () => {
    const image=await sharp({create:{width,height,channels:3,background:{r:220,g:180,b:40}}}).png().toBuffer();
    const p=await preprocess(image,'yolo');
    assert.deepEqual(p.tensor.dims,[1,3,640,640]);
    const letterbox=p.image.letterbox; assert.ok(letterbox);
    const scale=Math.min(640/width,640/height);
    assert.equal(letterbox.scaledWidth,Math.round(width*scale));assert.equal(letterbox.scaledHeight,Math.round(height*scale));
    const values=p.tensor.data as Float32Array;
    const center=320*640+320;
    assert.ok(Math.abs(values[center]-220/255)<1e-6);
    if(letterbox.left||letterbox.top) assert.ok(Math.abs(values[0]-114/255)<1e-6);
    const x1=width/4,y1=height/4,x2=width*3/4,y2=height*3/4;
    const sx=letterbox.scaledWidth/width,sy=letterbox.scaledHeight/height;
    const b={cx:letterbox.left+(x1+x2)/2*sx,cy:letterbox.top+(y1+y2)/2*sy,w:(x2-x1)*sx,h:(y2-y1)*sy,classId:16,score:.9};
    const found=postprocessYolo(output([b,{...b,score:.8}]),p.image);
    assert.equal(found.length,1,'existing class-aware NMS still suppresses duplicate');assert.equal(found[0].class,16);
    for (const [key,expected] of Object.entries({x1,y1,x2,y2}) as ['x1'|'y1'|'x2'|'y2',number][]) assert.ok(Math.abs(found[0][key]-expected)<0.001,key);
    // Correct rejection for detections wholly inside the padded stripe.
    if(letterbox.top>0) assert.equal(postprocessYolo(output([{...b,cy:letterbox.top/2,h:letterbox.top/2}]),p.image).length,0);
    if(letterbox.left>0) assert.equal(postprocessYolo(output([{...b,cx:letterbox.left/2,w:letterbox.left/2}]),p.image).length,0);
  });
}
test('partially padded YOLO11 box clips to image bounds; no cross-class suppression',()=>{
  const i={origWidth:640,origHeight:360,inputWidth:640,inputHeight:640,letterbox:{left:0,top:140,scaledWidth:640,scaledHeight:360}};
  const b={cx:320,cy:140,w:100,h:80,classId:16,score:.9};
  const results=postprocessYolo(output([b,{...b,classId:17,score:.8}]),i);
  assert.equal(results.length,2);assert.deepEqual(results.map(r=>[r.x1,r.y1,r.x2,r.y2]),[[270,0,370,40],[270,0,370,40]]);
});
test('no letterbox metadata retains legacy direct-coordinate projection',()=>{
  const i={origWidth:800,origHeight:400,inputWidth:640,inputHeight:640};
  const x=postprocessYolo(output([{cx:320,cy:320,w:320,h:320,classId:16,score:.9}]),i);
  assert.deepEqual([x[0].x1,x[0].y1,x[0].x2,x[0].y2],[200,100,600,300]);
});
test('RF-DETR preprocessing unchanged: 312 square, no letterbox',async()=>{
  const img=await sharp({create:{width:640,height:360,channels:3,background:'#5c8c68'}}).png().toBuffer();
  const p=await preprocess(img,'rfdetr');assert.deepEqual(p.tensor.dims,[1,3,312,312]);assert.equal(p.image.letterbox,undefined);
});
