let csrf;
export class RequestError extends Error {
  constructor(details, status) {
    super(details.message);
    this.code = details.code;
    this.status = status;
  }
}
export async function request(path, method = 'GET', body = undefined, binary = false) {
  let response;
  try {
    response = await fetch('/api/v1' + path, {
      method, credentials: 'same-origin', cache: 'no-store',
      headers: method === 'GET' ? {} : {'Content-Type': 'application/json', 'X-AIDuo-CSRF': csrf || ''},
      body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
    });
  } catch {
    throw new RequestError({code: 'connection', message: 'The workspace connection stopped. Check that AI Duo is running and retry.'}, 0);
  }
  if (!response.ok) {
    let error = {code: 'request_error', message: 'The workspace could not complete this action.'};
    try { error = (await response.json()).error ?? error; } catch { /* Invalid non-app response. */ }
    throw new RequestError(error, response.status);
  }
  if (binary) return response.blob();
  const data = await response.json();
  if (data.csrf) csrf = data.csrf;
  return data;
}
