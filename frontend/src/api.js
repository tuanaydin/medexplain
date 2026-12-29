// Sunucuyla konuşan tek dosya. Hata olursa kullanıcıya gösterilebilecek bir mesajla Error fırlatır.

async function request(method, path, body) {
  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Uygulamanın sunucusuna ulaşılamıyor. Siyah pencerenin açık olduğundan emin olun.");
  }
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}));
    throw new Error(typeof detail === "string" ? detail : "Girdiğiniz bilgileri kontrol edin.");
  }
  return response;
}

export const get = (path) => request("GET", path).then((r) => r.json());
export const post = (path, body) => request("POST", path, body).then((r) => r.json());
export const put = (path, body) => request("PUT", path, body).then((r) => r.json());
export const remove = (path) => request("DELETE", path).then((r) => r.json());

// Talimatlar inerken sunucu her belge için bir JSON satırı gönderir.
export async function downloadLeaflets(onProgress) {
  const reader = (await request("POST", "/leaflets")).body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    const lines = (buffer + value).split("\n");
    buffer = lines.pop();
    lines.forEach((line) => onProgress(JSON.parse(line)));
  }
}
