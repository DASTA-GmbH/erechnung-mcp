// SPDX-License-Identifier: Apache-2.0
import {chromium} from 'playwright-core';
import fs from 'node:fs';
import assert from 'node:assert/strict';
const root=process.argv[2]||'dataset',lib=process.argv[3]||'.';
const br=await chromium.launch(process.env.CHROMIUM?{executablePath:process.env.CHROMIUM}:{});
try {
 const p=await br.newPage();
 const errors=[];
 p.on('pageerror',e=>errors.push(String(e)));
 await p.route('**/*',r=>{
  const u=new URL(r.request().url()),n=u.pathname.slice(1);
  if(u.origin!=='http://127.0.0.1:8082')throw Error('Network disabled');
  if(!n)return r.fulfill({contentType:'text/html',body:'<!doctype html><title>Test</title>'});
  if(!['compare.js','pdf.js','pdf.worker.js'].includes(n))throw Error(n);
  return r.fulfill({contentType:'text/javascript',path:n==='compare.js'?new URL(n,import.meta.url).pathname:lib+'/'+n});
 });
 await p.goto('http://127.0.0.1:8082/');
 const answers=[];
 for(const test of fs.readFileSync(root+'/cases.jsonl','utf8').trim().split('\n').map(l=>JSON.parse(l))){
  const result=await p.evaluate(async base64=>(await import('./compare.js')).inspect(Uint8Array.from(atob(base64),c=>c.charCodeAt(0))),fs.readFileSync(root+'/'+test.pdf,'base64'));
  for(const row of result){
   if(row.status!==test.expected[row.key])console.log(test.id,row);
   assert.equal(row.status,test.expected[row.key]);
   assert.equal(row.xml,test.xml_values[row.key]);
   if(test.category!=='scan')assert.equal(row.pageValue,test.page_values[row.key]);
  }
  assert.equal(result.length,7);
  answers.push({id:test.id,observed:Object.fromEntries(result.map(r=>[r.key,r.status]))});
 }
 const checks=await p.evaluate(async b=>{
  const {compare,readXML}=await import('./compare.js');
  const bytes=Uint8Array.from(atob(b),c=>c.charCodeAt(0));
  const unknown=compare(bytes,['Invoice number: TEST-0001','Invoice number: TEST-0001','Net amount: 1,000','Due date: 31.02.2027','IBAN: DE99'].map(text=>({text,page:1})));
  let rejected=0;
  for(const x of ['<!DOCTYPE x><x/>','<invoice/>','<html>bad input'])try{readXML(new TextEncoder().encode(x))}catch{rejected++}
  return [unknown.every(x=>x.status==='unknown'),rejected];
 },fs.readFileSync(root+'/xml/DC-001.xml','base64'));
 assert.deepEqual(checks,[true,3]);assert.equal(answers.length,100);assert.deepEqual(errors,[]);
 console.log('PASS 100 fixtures / 700 field outcomes + ambiguous, missing and malformed inputs',br.version());
 fs.writeFileSync('observed.jsonl',answers.map(x=>JSON.stringify(x)).join('\n')+'\n');
}finally{await br.close()}
