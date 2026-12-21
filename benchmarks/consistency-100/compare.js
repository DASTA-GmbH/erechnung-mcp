// SPDX-License-Identifier: Apache-2.0
// Local text-layer comparison. Not an OCR, signature, authenticity or compliance check.
const RAM='urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100';
const RSM='urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100';
const UDT='urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100';
const tags={
 number:/^(?:Rechnungs(?:nummer|[- ]?Nr\.?)|Rechnung Nr\.?|Invoice (?:number|no\.?|#))\s*:?\s+(.+)$/i,
 order:/^(?:Bestell(?:nummer|[- ]?Nr\.?)|Kundenbestellung|Purchase order(?: number| no\.?)?|PO number)\s*:?\s+(.+)$/i,
 due:/^(?:Fällig(?: am|keitsdatum)|Zahlbar bis|Due date|Payment due(?: date)?)\s*:?\s+(.+)$/i,
 iban:/^IBAN\s*:?\s+(.+)$/i,
 net:/^(?:Nettobetrag|Summe netto|Gesamt netto|Net amount|Net total|Total excl\.? VAT)\s*:?\s+(.+)$/i,
 gross:/^(?:Bruttobetrag|Summe brutto|Gesamt brutto|Gross amount|Gross total|Total incl\.? VAT)\s*:?\s+(.+)$/i
};
function children(e,name,ns=RAM){return Array.from(e?.children||[]).filter(n=>n.localName===name&&n.namespaceURI===ns)}
function one(e,name,ns){const a=children(e,name,ns);return a.length===1?a[0]:null}
function value(e){return e&&!e.children.length&&e.textContent.length<=120?e.textContent.trim():''}
function norm(k,v,xml=false){
 if(!v||v.length>100)return null;
 v=v.trim().replace(/\s+/gu,' ');
 if(k==='iban'){v=v.replace(/ /g,'').toUpperCase();return /^[A-Z]{2}\d{2}[A-Z\d]{11,30}$/.test(v)?v:null}
 if(k==='due'){
  if(/^\d{2}\.\d{2}\.\d{4}$/.test(v))v=v.split('.').reverse().join('-');
  if(xml)v=v.replace(/^(\d{4})(\d\d)(\d\d)$/,'$1-$2-$3');
  if(!/^\d{4}-\d{2}-\d{2}$/.test(v)||!Number.isFinite(Date.parse(v)))return null;
  return new Date(v).toISOString().slice(0,10)===v?v:null;
 }
 if(k==='net'||k==='gross'){
  if(!xml){
   v=v.replace(/^(?:EUR|€)\s*|\s*(?:EUR|€)$/gi,'');
   if(/^-?\d{1,3}(?:\.\d{3})+,\d{2}$/.test(v))v=v.replaceAll('.','');
   else if(/^-?\d{1,3}(?:,\d{3})+\.\d{2}$/.test(v))v=v.replaceAll(',','');
   v=v.replace(',','.');
  }
  if(!/^-?\d{1,14}(?:\.\d{1,2})?$/.test(v))return null;
  const [whole,fraction='']=v.split('.');
  return whole.replace(/^(-?)0+(?=\d)/,'$1')+'.'+fraction.padEnd(2,'0');
 }
 return /^[\p{L}\p{N}][\p{L}\p{N}._/+-]{0,62}$/u.test(v)?v:null;
}
export function readXML(bytes){
 if(!bytes||bytes.length>4194304)throw Error('XML');
 const xml=new TextDecoder('utf-8',{fatal:true}).decode(bytes);
 if(/<!DOCTYPE|<!ENTITY/i.test(xml))throw Error('XML');
 const root=new DOMParser().parseFromString(xml,'application/xml').documentElement;
 if(root.localName!=='CrossIndustryInvoice'||root.namespaceURI!==RSM)throw Error('CII');
 const doc=one(root,'ExchangedDocument',RSM),txn=one(root,'SupplyChainTradeTransaction',RSM);
 const agreement=one(txn,'ApplicableHeaderTradeAgreement'),settle=one(txn,'ApplicableHeaderTradeSettlement');
 if(!settle||!doc)throw Error('CII');
 const sums=one(settle,'SpecifiedTradeSettlementHeaderMonetarySummation');
 const due=one(one(one(settle,'SpecifiedTradePaymentTerms'),'DueDateDateTime'),'DateTimeString',UDT);
 const bank=one(one(settle,'SpecifiedTradeSettlementPaymentMeans'),'PayeePartyCreditorFinancialAccount');
 const eur=value(one(settle,'InvoiceCurrencyCode'))==='EUR';
 const fields={number:value(one(doc,'ID')),order:value(one(one(agreement,'BuyerOrderReferencedDocument'),'IssuerAssignedID')),due:due?.getAttribute('format')==='102'?value(due):'',iban:value(one(bank,'IBANID')),net:eur?value(one(sums,'TaxBasisTotalAmount')):'',gross:eur?value(one(sums,'GrandTotalAmount')):''};
 const ids=new Map();
 const lines=children(txn,'IncludedSupplyChainTradeLineItem');
 if(lines.length>500)throw Error('limit');
 for(const line of lines){
  const id=value(one(one(line,'AssociatedDocumentLineDocument'),'LineID'));
  if(!/^\d{1,8}$/.test(id))continue;
  const sku=value(one(one(line,'SpecifiedTradeProduct'),'SellerAssignedID'));
  ids.set(id,ids.has(id)?'':sku);
 }
 for(const [id,sku] of ids)fields['item:'+id]=sku;
 if(!ids.size)fields.item='';
 return fields;
}
export function compare(bytes,lines){
 const fields=readXML(bytes);
 return Object.entries(fields).map(([field,raw])=>{
  const [key,id]=field.split(':');
  const pat=key==='item'?new RegExp('^(?:Position|Pos[.]?|Line) +'+(id||'(?!)')+' +(?:Artikel(?:nummer)?|Item(?: ID)?|SKU) *:? +(.+)$','i'):tags[key];
  const found=lines.map(r=>[pat.exec(r.text)?.[1],r.page]).filter(([x])=>x!==undefined);
  const x=norm(key,raw,true),v=found.length===1?norm(key,found[0][0]):null;
  return {key,id,raw,xml:x,pageValue:v,printed:found.length===1?found[0][0].slice(0,100):'',page:found.length===1?found[0][1]:null,ambiguous:found.length>1,status:x===null||v===null?'unknown':x===v?'match':'different'};
 });
}
function groupRows(content,num){
 const bins=new Map();
 for(const it of content.items){
  if(!it.str?.trim()||Math.abs(it.transform[1])>0.01||Math.abs(it.transform[2])>0.01)continue;
  const x=it.transform[4],y=Math.round(it.transform[5]);
  if(!bins.has(y))bins.set(y,[]);
  bins.get(y).push([x,it.str]);
 }
 return [...bins.values()].map(parts=>({page:num,text:parts.sort((a,b)=>a[0]-b[0]).map(p=>p[1].trim()).join(' ').replace(/\s+/gu,' ').trim()}));
}
export async function inspect(data){
 if(!(data instanceof Uint8Array)||data.length>16*1024*1024||!new TextDecoder().decode(data.slice(0,8)).startsWith('%PDF-'))throw Error('PDF');
 const lib=await import('./pdf.js');
 lib.GlobalWorkerOptions.workerSrc=new URL('./pdf.worker.js',import.meta.url).href;
 const job=lib.getDocument({data,isEvalSupported:false,useWasm:false,enableXfa:false,verbosity:0,stopAtErrors:true});
 try{
  const pdf=await job.promise;
  if(pdf.numPages>24)throw Error('limit');
  const files=await pdf.getAttachments();
  const attachments=files instanceof Map?[...files]:Object.entries(files||{});
  const xml=attachments.filter(([,a])=>/\.xml$/i.test(a.filename));
  if(xml.length!==1||attachments.length>32||!/^(factur-x|zugferd-invoice|zugferd|xrechnung)\.xml$/i.test(xml[0][1].filename))throw Error('CII');
  const bytes=await pdf.getAttachmentContent(xml[0][0]);
  const rows=[];
  let count=0;
  for(let n=1;n<=pdf.numPages;n++){
    const page=await pdf.getPage(n);const content=await page.getTextContent();
    count+=content.items.length;if(count>60000)throw Error('limit');
    if(page.rotate===0)rows.push(...groupRows(content,n));
    page.cleanup();
  }
  return compare(bytes,rows);
 }finally{await job.destroy()}
}
