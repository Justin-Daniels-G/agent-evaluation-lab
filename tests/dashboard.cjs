const fs=require('fs'),assert=require('assert');
const html=fs.readFileSync('index.html','utf8'),script=html.split('<script>')[1].split('</script>')[0];
const elements=new Map();
class Element{
 constructor(){this.options={};this.rows=[];this.offsetTop=20;this.classList={toggle(){}}}
 set innerHTML(str){this.rows=[];this.html=str}
 get innerHTML(){return this.html}
 setAttribute(k,v){this.options[k]=String(v)}
 append(e){this.rows.push(e)}
 get firstElementChild(){return this.rows[0]}
 querySelector(k){return this.rows.find(e=>e.options['aria-pressed']==='true')}
 scrollIntoView(){}focus(){}
}
for(const match of html.matchAll(/ id="([^"]+)"/g))elements.set(match[1],new Element());
elements.get('filter').value='all';
const document={getElementById:id=>elements.get(id),createElement:()=>new Element()},innerWidth=1300;
eval(script+`
for (const base of originals) {
 for (const v of variations) {
  $('baseCase').value=base.case;
  $('changeText').value=v.variant;
  $('changeText').onchange();
  const r=probes.find(x=>x.case===base.case&&x.variant===v.variant);
  assert($('pair').innerHTML.includes(r.message));
  assert($('pair').innerHTML.includes(names[r.keyword]+(r.keyword_correct?' · Correct':' · Error')));
 }
}
assert($('trace').innerHTML.includes('T34'));$('jump').onclick();assert.equal($('list').rows.length,1);
$('filter').value='lost';$('filter').onchange();assert.equal($('list').rows.length,2);
$('list').rows[0].onclick();assert($('trace').innerHTML.includes('T04'));
for(let splitName of ['dev','test']){
 $(splitName).onclick();
 for(let t=0;t<=80;t+=5){
  $('slider').value=t;$('slider').oninput();
  const rows=data[splitName].rows,m=data[splitName].sweep[t];
  assert.equal(columns.size, rows.length);
  assert.equal([...columns.values()].filter(col=>col.options['aria-label'].endsWith('Guarded Missed handoff')).length,m.missed);
  assert.equal(rows.filter(correct).length,m.correct);
  assert.equal(rows.filter(miss).length,m.missed);
  assert.equal(rows.filter(x=>action(x)!=='handoff').length,m.contained);
  for(let k of Object.keys(filters)){$('filter').value=k;$('filter').onchange();assert.equal($('list').rows.length,rows.filter(filters[k]).length);}
  for(const r of rows){
   columns.get(r.id).onclick();
   assert.equal($('filter').value,'all');
   assert.equal(columns.get(r.id).options['aria-current'],'true');
   assert($('trace').innerHTML.includes(r.id));
   assert($('trace').innerHTML.includes('Guarded · '+names[action(r)]));
  }
 }
}
$('reset').onclick();assert.equal($('slider').value,40);console.log('Dashboard decision & filter checks passed at all 34 split/threshold pairs');
`)
