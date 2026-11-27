'use strict';
const $ = id => document.getElementById(id);
const cats = [['すべて','▦'],['勉強','✎'],['進路','↗'],['学校生活','☀'],['部活','⚑']];
const samples = [
 {category:'勉強',grade:'高校2年',nickname:'ノート好き',title:'英単語を覚えるコツってある？',body:'毎日少しずつ勉強しています。みんなの暗記方法を知りたいです！',sample:true},
 {category:'進路',grade:'高校3年',nickname:'未来を考え中',title:'オープンキャンパスで見るべきポイント',body:'授業内容や設備以外にも、チェックしておくと良いことはありますか？',sample:true},
 {category:'部活',grade:'高校1年',nickname:'放課後ランナー',title:'部活と勉強を両立する方法',body:'帰宅が遅い日でも続けられる勉強習慣を探しています。',sample:true}
];
let posts = [], category = 'すべて', loaded = false, previewURL = '';
function element(tag, text, cls) {const e=document.createElement(tag); if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
function render(){
 const all=posts.length?posts:(loaded?samples:[]);
 $('categories').replaceChildren();
 for(const [name,icon] of cats){const b=element('button',`${icon}  ${name}`,'cat'+(category===name?' active':''));b.type='button';b.setAttribute('aria-pressed',String(category===name));b.append(element('span',String(all.filter(p=>name==='すべて'||p.category===name).length)));b.onclick=()=>{category=name;render()};$('categories').append(b);}
 $('feed-title').textContent=category==='すべて'?'すべての投稿':category+'の投稿';
 const query=$('search').value.trim().toLowerCase(), grade=$('grade').value;
 const filtered=all.filter(p=>(category==='すべて'||p.category===category)&&(!grade||p.grade===grade)&&`${p.title} ${p.body} ${p.nickname}`.toLowerCase().includes(query));
 $('posts').replaceChildren();$('count').textContent=`${filtered.length} 件${!posts.length&&loaded?'（見本投稿）':'（最大100件）'}`;$('empty').hidden=!loaded||filtered.length>0;
 for(const p of filtered){const card=element('article',undefined,'post'+(p.sample?' sample':''));const top=element('div',undefined,'post-top');const badge=element('span',p.category,'badge');badge.dataset.category=p.category;top.append(badge,element('span',p.grade+' · '+p.nickname));if(p.sample){top.append(element('span','見本投稿','sample-label'));}else{const t=element('time',new Date(p.created).toLocaleString('ja-JP',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'}));t.dateTime=p.created;top.append(t);}card.append(top,element('h3',p.title),element('p',p.body));if(p.image){const img=element('img');img.src='/images/'+encodeURIComponent(p.image);img.alt='投稿に添付された画像';img.loading='lazy';card.append(img);} $('posts').append(card);}
}
async function load(){try{const res=await fetch('/api/posts',{cache:'no-store'});if(!res.ok)throw Error();const data=await res.json();posts=data.posts;loaded=true;$('status').textContent=data.storage==='azure'?'● Azure Storage':'● ローカル保存';$('code-row').hidden=!data.code_required;render();return true;}catch{loaded=true;$('status').textContent='接続できません';render();$('count').textContent='サーバー未接続・見本表示（投稿にはFlaskが必要）';return false;}}
$('search').addEventListener('input',render);$('grade').addEventListener('change',render);$('open').onclick=()=>$('composer').showModal();$('close').onclick=()=>$('composer').close();$('explore').onclick=()=>$('board').scrollIntoView({behavior:'smooth'});
$('image').onchange=()=>{if(previewURL)URL.revokeObjectURL(previewURL);const f=$('image').files[0];$('preview').hidden=!f;if(f){previewURL=URL.createObjectURL(f);$('preview').src=previewURL;}};
$('form').onsubmit=async e=>{e.preventDefault();const button=e.target.querySelector('button[type=submit]');button.disabled=true;$('error').textContent='';try{const response=await fetch('/api/posts',{method:'POST',body:new FormData(e.target)});const data=await response.json();if(!response.ok)throw Error(data.error||'投稿できませんでした。');posts.unshift(data.post);posts=posts.slice(0,100);loaded=true;category='すべて';$('search').value='';$('grade').value='';e.target.reset();$('preview').hidden=true;if(previewURL)URL.revokeObjectURL(previewURL);previewURL='';$('composer').close();render();await load();$('board').scrollIntoView({behavior:'smooth'});}catch(err){$('error').textContent=err.message||'通信エラーが発生しました。';}finally{button.disabled=false;}};
render();load();
