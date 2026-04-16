/**
 * Consume a Server-Sent Events stream.
 * Uses the native fetch API (Node 18+) — no extra dependencies required.
 *
 * @param {string}   url      Full URL of the SSE endpoint
 * @param {object}   options  fetch init options (method, headers, body, signal)
 * @param {function} onEvent  async (eventName, parsedData) => void — called per event
 * @returns {Promise<void>}   resolves when the stream ends (event: done or error)
 */
async function consumeSSE(url, options, onEvent) {
  const res = await fetch(url, {
    ...options,
    headers: { ...options.headers, Accept: 'text/event-stream' },
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`SSE request failed ${res.status}: ${text}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let currentEvent = 'message';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    // Split on newlines, keep incomplete last line in buffer
    const lines = buffer.split('\n');
    buffer = lines.pop();

    for (const line of lines) {
      if (line.startsWith('event:')) {
        currentEvent = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        const raw = line.slice(5).trim();
        try {
          const data = JSON.parse(raw);
          await onEvent(currentEvent, data);
          if (currentEvent === 'done' || currentEvent === 'error') {
            await reader.cancel();
            return;
          }
        } catch {
          // skip non-JSON data lines (keep-alives, comments, etc.)
        }
        // Reset event name after data line per SSE spec
        currentEvent = 'message';
      }
    }
  }
}

module.exports = { consumeSSE };
