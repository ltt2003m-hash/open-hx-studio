import React, { useEffect, useState } from 'react'
import { FolderClock, Save, Trash2, Upload } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'

export interface SavedSnapshot {
  id: string
  title: string
  params: Record<string, any>
  summary: Record<string, any>
  updated_at: string
}

const STORAGE_KEY = 'open_hx_local_history_v2'

interface HistoryDialogProps {
  open: boolean
  onOpenChange: (v: boolean) => void
  lang: 'en' | 'zh'
  currentParams: Record<string, any>
  currentSummary: Record<string, any>
  onLoadSnapshot: (params: Record<string, any>) => void
}

export function HistoryDialog({
  open,
  onOpenChange,
  lang,
  currentParams,
  currentSummary,
  onLoadSnapshot,
}: HistoryDialogProps) {
  const zh = lang === 'zh'
  const [title, setTitle] = useState('')
  const [items, setItems] = useState<SavedSnapshot[]>([])

  const loadList = async () => {
    const api = window.pywebview?.api
    if (api?.history_list) {
      try {
        const res = await api.history_list()
        if (res?.items) {
          setItems(res.items)
          return
        }
      } catch {
        /* fallback */
      }
    }
    try {
      const raw = localStorage.getItem(STORAGE_KEY)
      setItems(raw ? JSON.parse(raw) : [])
    } catch {
      setItems([])
    }
  }

  useEffect(() => {
    if (open) loadList()
  }, [open])

  const handleSave = async () => {
    const cleanTitle = title.trim() || `HX-${new Date().toLocaleTimeString()}`
    const snap: SavedSnapshot = {
      id: `hx-${Date.now().toString(36)}`,
      title: cleanTitle,
      params: currentParams,
      summary: currentSummary,
      updated_at: new Date().toLocaleString(),
    }
    const api = window.pywebview?.api
    if (api?.history_save) {
      try {
        await api.history_save(snap)
        setTitle('')
        await loadList()
        toast.success(zh ? `已保存到本地 SQLite: ${cleanTitle}` : `Saved to desktop SQLite: ${cleanTitle}`)
        return
      } catch {
        /* fallback */
      }
    }
    const next = [snap, ...items].slice(0, 30)
    setItems(next)
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
    } catch {
      /* ignore */
    }
    setTitle('')
    toast.success(zh ? `已保存项目快照: ${cleanTitle}` : `Saved project snapshot: ${cleanTitle}`)
  }

  const handleDelete = async (id: string) => {
    const api = window.pywebview?.api
    if (api?.history_delete) {
      try {
        await api.history_delete(id)
        await loadList()
        return
      } catch {
        /* fallback */
      }
    }
    const next = items.filter((x) => x.id !== id)
    setItems(next)
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
    } catch {
      /* ignore */
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent id="historyModal" className={`max-w-xl ${open ? 'open' : ''}`}>
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <FolderClock className="h-5 w-5 text-primary" />
            {zh ? '本地工程项目历史快照' : 'Local Project History'}
          </DialogTitle>
          <DialogDescription>
            {zh
              ? '100% 本地离线存储（桌面版使用 SQLite，网页版使用浏览器本地存储），绝不上传云端。'
              : '100% local offline persistence (SQLite on Desktop .exe, localStorage in Browser).'}
          </DialogDescription>
        </DialogHeader>

        <div className="flex gap-2">
          <Input
            id="historyTitleInput"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder={zh ? '输入项目名称，如：二期干燥线 304 蒸汽盘管' : 'Project name, e.g. Phase-2 304 Steam Coil'}
            onKeyDown={(e) => e.key === 'Enter' && handleSave()}
          />
          <Button id="btnSaveHistoryProject" onClick={handleSave} className="shrink-0 gap-1.5">
            <Save className="h-4 w-4" />
            {zh ? '保存快照' : 'Save'}
          </Button>
        </div>

        <div id="historyListContainer" className="max-h-72 space-y-2 overflow-y-auto pr-1">
          {items.length === 0 ? (
            <div className="rounded-lg border border-dashed border-border p-6 text-center text-sm text-muted-foreground">
              {zh ? '暂无保存的项目快照' : 'No saved project snapshots yet.'}
            </div>
          ) : (
            items.map((it) => (
              <div
                key={it.id}
                className="history-row flex items-center justify-between gap-3 rounded-lg border border-border bg-muted/30 px-3 py-2.5"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2 font-semibold text-sm">
                    <span className="truncate">{it.title}</span>
                    {it.summary?.duty_kw != null && (
                      <Badge variant="secondary" className="tabular text-xs">
                        {it.summary.duty_kw} kW · {it.summary.mass_kg ?? '--'} kg
                      </Badge>
                    )}
                  </div>
                  <div className="text-xs text-muted-foreground">{it.updated_at}</div>
                </div>
                <div className="flex shrink-0 gap-1.5">
                  <Button
                    size="sm"
                    variant="secondary"
                    className="btn-hist-load h-7 gap-1 px-2.5 text-xs"
                    onClick={() => {
                      onLoadSnapshot(it.params)
                      onOpenChange(false)
                      toast.success(zh ? `已载入: ${it.title}` : `Loaded: ${it.title}`)
                    }}
                  >
                    <Upload className="h-3.5 w-3.5" />
                    {zh ? '载入' : 'Load'}
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="btn-hist-del h-7 w-7 p-0 text-destructive hover:text-destructive"
                    onClick={() => handleDelete(it.id)}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>
            ))
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}
