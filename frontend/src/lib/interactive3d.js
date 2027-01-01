// CreatorOne Interactive Graphics Engine (PlayCanvas, MIT): live 3D pages for a model, a Gaussian splat, a scene
// plan or the CineVerse 3D theater. The server writes the page; the browser puts in the address it already has
// (a blob: URL of the signed-in download, or the film's own stream), so no address travels through the server.
// WebGPU when the browser has it, otherwise WebGL2 (which also draws without a graphics card).
export async function openInteractive(api, path, { view, url, start = 0, title = 'CreatorOne 3D' }) {
  const win = window.open('', '_blank');
  try {
    const r = await api.post(path, { view, start, title });
    const safe = JSON.stringify(String(url)).slice(1, -1);
    const html = r.data.html.split(r.data.token).join(safe);
    const page = URL.createObjectURL(new Blob([html], { type: 'text/html' }));
    if (win) win.location = page; else window.location.assign(page);
  } catch (e) {
    if (win) win.close();
    throw e;
  }
}
