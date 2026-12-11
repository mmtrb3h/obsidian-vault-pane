import React from 'react'
import { createRoot } from 'react-dom/client'
import { Explorer, TextNote, api, back, selected } from './vault.jsx'
import './pane.css'

const root = createRoot(document.getElementById('root'))
async function openVault() {
  if (!selected) {
    root.render(<Explorer/>)
    return
  }
  const response = await fetch(api('document', selected))
  if (!response.ok) throw Error(await response.text())
  const note = await response.json()
  document.title = selected.split('/').pop()
  if (note.drawing) {
    const url = 'obsidian://open?' + new URLSearchParams({path:note.path})
    root.render(<><header>{back()}<strong>{document.title}</strong></header>
      <p style={{padding:'0 16px'}}><a href={url}>この図面をObsidianで開く</a></p></>)
  } else {
    root.render(<TextNote note={note}/>)
  }
}
openVault().catch(error => root.render(<p role="alert">{error.message}</p>))
