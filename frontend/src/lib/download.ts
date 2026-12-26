import { toast } from 'sonner'

declare global {
  interface Window {
    pywebview?: {
      api?: {
        save_file?: (filename: string, content: string, isBase64?: boolean) => Promise<{ ok?: boolean; saved?: boolean; path?: string }>
        save_url_file?: (urlPath: string, defaultFilename: string) => Promise<{ ok?: boolean; saved?: boolean; path?: string }>
        open_folder?: (path?: string) => Promise<{ ok?: boolean; path?: string }>
        choose_output_dir?: () => Promise<{ ok?: boolean; path?: string }>
        history_list?: () => Promise<{ ok?: boolean; items?: any[] }>
        history_save?: (payload: any) => Promise<{ ok?: boolean; item?: any }>
        history_delete?: (id: string) => Promise<{ ok?: boolean; deleted?: string; found?: boolean }>
      }
    }
  }
}

export function downloadTextFile(filename: string, content: string, mime = 'text/plain;charset=utf-8', lang: 'en' | 'zh' = 'en') {
  const api = window.pywebview?.api
  if (api?.save_file) {
    api
      .save_file(filename, String(content ?? ''), false)
      .then((res) => {
        if (res?.saved) {
          toast.success(lang === 'zh' ? `已通过原生保存框导出: ${res.path || filename}` : `Saved via native dialog: ${res.path || filename}`)
        }
      })
      .catch(() => browserBlobDownload(filename, content, mime))
    return
  }
  browserBlobDownload(filename, content, mime)
  toast.success(lang === 'zh' ? `已导出 ${filename}` : `Downloaded ${filename}`)
}

function browserBlobDownload(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
