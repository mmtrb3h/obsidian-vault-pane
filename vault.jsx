import React, { useEffect, useRef, useState } from 'react'

const params = new URLSearchParams(location.search)
const dir = params.get('dir') || ''
export const selected = params.get('file')
const parent = path => path.split('/').slice(0, -1).join('/')
const join = (a,b) => a ? a + '/' + b : b
const entry = (key,path) => 'vault?' + new URLSearchParams({[key]: path})
export const api = (op,path) => op + '?' + new URLSearchParams({path})
export const back = () => <a className="back" href={entry('dir', parent(selected || ''))}>‹ ファイル一覧</a>

async function request(op, path, init) {
  const response = await fetch(api(op,path), init)
  if (!response.ok) throw Error((await response.text()) || '処理できませんでした')
  return response.json()
}

function Breadcrumbs({ vault }) {
  const crumbs = dir.split('/').filter(Boolean)
  return <nav aria-label="現在のフォルダ"><a href="vault">{vault}</a>{crumbs.map((name,i)=>
    <React.Fragment key={i}><span>›</span><a href={entry('dir',crumbs.slice(0,i+1).join('/'))}>{name}</a></React.Fragment>)}</nav>
}

export function Explorer({blankDrawing}) {
  const labels = {markdown:'ノート', ...(blankDrawing ? {drawing:'図面'} : {}), folder:'フォルダ'}
  const [listing,setListing] = useState({vault:'',items:[]})
  const [kind,setKind] = useState('')
  const [name,setName] = useState('')
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)
  const upload = useRef(null)
  const refresh = () => request('list',dir).then(data=>{setListing(data); document.title=data.vault+' · '+(dir || 'ファイル')}).catch(e=>setError(e.message))
  useEffect(()=>{refresh();window.addEventListener('focus',refresh);return ()=>window.removeEventListener('focus',refresh)},[])
  async function create(e) {
    e.preventDefault();setError('');setBusy(true)
    try {
      const data = {kind,name}
      if (kind==='drawing') data.raw=blankDrawing()
      const result = await request('create',dir,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
      location.assign(entry(kind==='folder'?'dir':'file',join(dir,result.name)))
    } catch(err) {setError(err.message);setBusy(false)}
  }
  async function addFiles(e) {
    setBusy(true);setError('')
    try {
      for(const file of e.target.files) await request('upload',join(dir,file.name),{method:'POST',body:file})
    } catch(err){setError(err.message)}
    finally {e.target.value='';await refresh();setBusy(false)}
  }
  function priority(item) {
    return item.folder ? 0 : 1
  }
  const sorted=[...listing.items].sort((a,b)=>priority(a)-priority(b) || a.name.localeCompare(b.name,'ja',{numeric:true}))
  return <section className="explorer"><Breadcrumbs vault={listing.vault}/>
    <h1>{dir ? dir.split('/').pop() : listing.vault}</h1>
    <div className="actions">{Object.entries(labels).map(([key,label])=><button key={key} disabled={busy} onClick={()=>{setKind(key);setName('');setError('')}}>＋ {label}</button>)}<button disabled={busy} onClick={()=>upload.current.click()}>取り込む</button><input type="file" hidden multiple ref={upload} onChange={addFiles}/></div>
    {kind && <form onSubmit={create}><input key={kind} autoFocus aria-label={labels[kind]+'名'} placeholder={labels[kind]+'名'} value={name} onChange={e=>setName(e.target.value)}/><button disabled={!name.trim() || busy}>作成</button><button type="button" onClick={()=>setKind('')}>取消</button></form>}
    {error && <p role="alert">{error}</p>}
    <div className="entries">{sorted.map(item=>{
      const path=join(dir,item.name), note=/\.md$/i.test(item.name)
      return <a className="entry" key={path} download={!item.folder && !note ? item.name : undefined} href={item.folder?entry('dir',path):note?entry('file',path):api('download',path)}>
        <span className={item.folder?'icon folder':'icon sheet'} aria-hidden="true"/><span>{item.name}</span>{item.folder && <small>›</small>}</a>
    })}</div>{listing.vault && !sorted.length && <p>このフォルダは空です。</p>}</section>
}

export function TextNote({note}) {
  const [content,setContent] = useState(note.text)
  const [saved,setSaved] = useState(note.text)
  const [revision,setRevision] = useState(note.revision)
  const [saving,setSaving] = useState(false)
  const [error,setError] = useState('')
  const dirty=content!==saved
  useEffect(()=>{
    const guard=e=>{if(dirty || saving){e.preventDefault();e.returnValue=''}}
    window.addEventListener('beforeunload',guard)
    return ()=>window.removeEventListener('beforeunload',guard)
  },[dirty,saving])
  async function save(){
    if(saving || !dirty)return
    setSaving(true);setError('')
    try {
      const result=await request('save',selected,{method:'POST',headers:{'Content-Type':'text/plain;charset=utf-8','If-Match':revision},body:content})
      setSaved(content);setRevision(result.revision)
    } catch(e){setError(e.message)}
    finally{setSaving(false)}
  }
  return <><header>{back()}<strong>{selected.split('/').pop()}</strong><button disabled={!dirty || saving} onClick={save}>{saving?'保存中…':dirty?'保存':'保存済み'}</button></header>
    {error&&<p role="alert">{error}</p>}<textarea className="note" aria-label="本文" value={content} onChange={e=>setContent(e.target.value)} onKeyDown={e=>{if((e.metaKey||e.ctrlKey)&&e.key==='s'){e.preventDefault();save()}}}/></>
}
