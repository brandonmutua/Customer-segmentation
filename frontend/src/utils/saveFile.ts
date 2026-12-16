/** Hand a file to the browser as a download. The file name is cleaned so it is safe on every system. */
export function saveBlob(blob: Blob, filename: string) {
  const safeName = filename.replace(/[^A-Za-z0-9._-]/g, '_')
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = safeName
  document.body.appendChild(link)
  link.click()
  link.remove()
  // Free the memory once the browser has started the download.
  window.setTimeout(() => URL.revokeObjectURL(url), 10_000)
}
