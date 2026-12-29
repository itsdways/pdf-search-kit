'use strict';
const $=id=>document.getElementById(id);
const input=$('file'), zone=$('zone'), rows=$('rows'), status=$('status');
const tags={
  likely_image_only:'Likely image-only',
  likely_scan_with_marginal_text:'Likely scan with header or footer text',
  mixed_with_embedded_text:'Large image and embedded text',
  embedded_text:'Embedded body text found',
  uncertain:'Uncertain'
};
let pending=false;
async function run(file) {
  if (!file || pending) return;
  $('results').hidden=true;
  rows.replaceChildren();
  if(!file.size || file.size>25*1024*1024) {
    status.textContent='Select a PDF up to 25 MiB.';
    return;
  }
  pending=true;
  input.disabled=true;
  status.textContent='Checking the text layer and image coverage…';
  try {
    const response=await fetch('/check',{method:'POST',headers:{'Content-Type':'application/pdf'},body:file});
    const result=await response.json();
    if(!response.ok) throw new Error(result.error);
    for(const page of result.pages) {
      const row=document.createElement('tr');
      for(const value of [page.page,tags[page.category],page.words,page.reason]) {
        const cell=document.createElement('td');
        cell.textContent=value;
        row.append(cell);
      }
      rows.append(row);
    }
    $('results').hidden=false;
    status.textContent='Checked '+result.pages.length+(result.pages.length===1?' page.':' pages.');
  } catch (error) {
    status.textContent=error.message || 'Could not check the document.';
  } finally {
    input.disabled=false;
    input.value='';
    pending=false;
  }
}
input.addEventListener('change',()=>run(input.files[0]));
zone.addEventListener('dragover',e=>{e.preventDefault();zone.classList.add('over');});
zone.addEventListener('dragleave',()=>zone.classList.remove('over'));
zone.addEventListener('drop',e=>{e.preventDefault();zone.classList.remove('over');run(e.dataTransfer.files[0]);});
