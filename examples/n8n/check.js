// Apache-2.0 | DASTA GmbH. Narrow demo: whole units, EUR, one received quantity per SKU.
// Return an explicit manual review on unsupported inputs. This node never approves payment.
const source = $("Three sample cases").all();
function check(doc, ref) {
  function requireValue(ok, reason) { if (!ok) throw Error(reason); }
  function str(x) { return String(x?._ ?? x ?? '').trim(); }
  function integer(x) { const s = str(x); requireValue(/^[1-9]\d{0,4}$/.test(s),'quantity');return Number(s); }
  function cents(x) {
    const s = str(x);requireValue(/^\d{1,7}(\.\d{1,2})?$/.test(s),'price');
    const [a,b=''] = s.split('.'); return Number(a)*100+Number(b.padEnd(2,'0'));
  }
  const header = doc.Invoice;
  requireValue(header && str(header['cbc:DocumentCurrencyCode'])==='EUR' && str(header['cbc:InvoiceTypeCode'])==='380' && !header['cac:AllowanceCharge'],'invoice type, currency or allowance');
  const orderID = str(header['cac:OrderReference']?.['cbc:ID']);
  requireValue(orderID && str(header['cbc:ID']), 'missing reference');
  const lines = [header['cac:InvoiceLine']].flat(), seen = new Set(), tasks=[];
  let difference=0;
  for (const l of lines) {
    const sku = str(l?.['cac:Item']?.['cac:SellersItemIdentification']?.['cbc:ID']);
    requireValue(sku && !seen.has(sku),'missing or repeated SKU');
    seen.add(sku);
    const matching = rows => rows.filter(r=>r.order_id===orderID && r.sku===sku);
    const po=matching(ref.orders), gr=matching(ref.receipts);
    requireValue(po.length===1 && gr.length===1,'ambiguous or missing match');
    const order=po[0], receipt=gr[0], quantity=l['cbc:InvoicedQuantity'], price=l['cac:Price'];
    const attr=(x,k)=>x?.$?.[k]??x?.[k];
    requireValue(order.currency==='EUR' && attr(price?.['cbc:PriceAmount'],'currencyID')==='EUR' && order.unit===receipt.unit && order.unit===attr(quantity,'unitCode') && !l['cac:AllowanceCharge'] && !price?.['cbc:BaseQuantity'],'units or pricing basis');
    const billed=integer(quantity), received=integer(receipt.quantity), ordered=integer(order.quantity);
    const actual=cents(price['cbc:PriceAmount']), expected=cents(order.unit_price);
    requireValue(cents(l['cbc:LineExtensionAmount'])===billed*actual,'line total');
    const add=(team,reason,reference,invoice,delta)=>tasks.push({team,sku,reason,reference,invoice,netDeltaCents:delta});
    if (actual!==expected) add('Purchasing','unit price (cents)',expected,actual,billed*(actual-expected));
    if (billed!==received) add('Warehouse','quantity received',received,billed,(billed-received)*expected);
    if (billed>ordered) add('Purchasing','order limit',ordered,billed,0);
    difference+=billed*actual-received*expected;
  }
  requireValue(seen.size===ref.orders.length && seen.size===ref.receipts.length,'partial order');
  return {invoice:str(header['cbc:ID']),orderID,status:tasks.length?'REVIEW':'MATCH',netDeltaEUR:(difference/100).toFixed(2),tasks};
}
return $input.all().map(({json},i)=>{
  const ref=source[i].json;
  try {return {json:{scenario:ref.scenario,...check(json,ref)},pairedItem:{item:i}};}
  catch(e){return {json:{scenario:ref.scenario,status:'MANUAL',reason:e.message},pairedItem:{item:i}};}
});
