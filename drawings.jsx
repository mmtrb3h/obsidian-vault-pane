import React, { useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Tldraw, createTLStore, defaultShapeUtils, defaultBindingUtils } from 'tldraw'
import { getAssetUrls } from '@tldraw/assets/selfHosted'
import 'tldraw/tldraw.css'
import './pane.css'

import { Explorer, TextNote, api, back, selected } from './vault.jsx'
const inVault = location.pathname.endsWith('/vault')
const drawingUrl = inVault ? api('note',selected) : 'note'
const assets = getAssetUrls({ baseUrl: new URL('assets', location.href).href })
const root = createRoot(document.getElementById('root'))

function blankDrawing() {
  const store = createTLStore({shapeUtils:defaultShapeUtils,bindingUtils:defaultBindingUtils})
  store.ensureStoreIsUsable()
  const raw = {tldrawFileFormatVersion:1, schema:store.schema.serialize(), records:Object.values(store.serialize('document'))}
  store.dispose()
  return raw
}

function Drawing({ note, store }) {
  const [status, setStatus] = useState('保存済み')
  const [retry, setRetry] = useState(null)

  function mount(editor) {
    editor.user.updateUserPreferences({ locale: 'ja' })
    editor.zoomToFit({ inset: 40 })
    let revision = note.revision
    let baseline = store.serialize('document')
    let saving = false
    let dirty = false
    let blocked = false
    let timer
    function beforeUnload(e) {
      if (dirty || saving) { e.preventDefault(); e.returnValue = '' }
    }
    async function save() {
      if (saving || blocked) return
      clearTimeout(timer)
      saving = true
      setRetry(null)
      try {
        while (dirty) {
          dirty = false
          const next = store.serialize('document')
          const put = Object.values(next).filter(r => r !== baseline[r.id])
          const remove = Object.keys(baseline).filter(id => !(id in next))
          if (put.length || remove.length) {
            const response = await fetch(drawingUrl, {
              method: 'POST', headers: { 'Content-Type': 'application/json', 'If-Match': revision },
              body: JSON.stringify({ put, remove })
            })
            if (response.status === 409) {
              blocked = true
              throw Error('元のノートが更新されました。編集中の図を退避してから再読み込みしてください')
            }
            if (!response.ok) throw Error('保存できませんでした')
            revision = (await response.json()).revision
          }
          baseline = next
        }
        setStatus('保存済み')
      } catch (error) {
        dirty = true
        setStatus(error.message)
        setRetry(() => blocked ? null : save)
      } finally { saving = false }
    }
    const stop = store.listen(() => {
      dirty = true
      if (blocked) return
      setStatus('保存中…')
      clearTimeout(timer)
      timer = setTimeout(save, 180)
    }, { scope: 'document', source: 'user' })
    const flush = () => { if (dirty && document.hidden) save() }
    window.addEventListener('beforeunload', beforeUnload)
    document.addEventListener('visibilitychange', flush)
    return () => {
      stop()
      clearTimeout(timer)
      window.removeEventListener('beforeunload', beforeUnload)
      document.removeEventListener('visibilitychange', flush)
    }
  }

  function download() {
    const raw = {...note.raw, records: store.allRecords()}
    const url = URL.createObjectURL(new Blob([JSON.stringify(raw)], {type:'application/json'}))
    const link = document.createElement('a')
    link.href = url
    link.download = note.name.replace(/\.md$/, '') + '.tldr'
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return <><header>{inVault && back()}<strong>{note.name.replace(/\.md$/, '')}</strong><span role="status">{status}</span>{retry && <button onClick={retry}>再試行</button>}{status !== '保存済み' && status !== '保存中…' && <button onClick={download}>図を退避</button>}</header><main><Tldraw licenseKey={process.env.TLDRAW_LICENSE_KEY} store={store} assetUrls={assets} onMount={mount} /></main></>
}

async function start() {
  if (inVault) {
    if (!selected) {root.render(<Explorer blankDrawing={blankDrawing}/>);return}
    const doc = await fetch(api('document',selected))
    if (!doc.ok) throw Error(await doc.text())
    const data = await doc.json()
    document.title = selected.split('/').pop()
    if (!data.drawing) {root.render(<TextNote note={data}/>);return}
  }
  const res = await fetch(drawingUrl)
  if (!res.ok) throw Error(await res.text())
  const note = await res.json()
  const store = createTLStore({
    shapeUtils: defaultShapeUtils, bindingUtils: defaultBindingUtils,
    snapshot: { schema: note.raw.schema, store: Object.fromEntries(note.raw.records.map(r => [r.id,r])) }
  })
  document.title = note.name
  root.render(<Drawing note={note} store={store}/>)
}
start().catch(e => root.render(<p>図面を開けませんでした。{e.message}</p>))
