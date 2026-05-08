"use client";

export function CodeSnippets({ apiKey }: { apiKey: string | null }) {
  const key = apiKey ?? "YOUR_API_KEY";
  const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "https://yourdomain.com";

  const python = `import requests

response = requests.post(
    "${apiBase}/v1/chat/completions",
    headers={"Authorization": "Bearer ${key}"},
    json={
        "model": "openai/gpt-4o-mini",
        "messages": [{"role": "user", "content": "Hello!"}],
        "stream": True,
    },
    stream=True,
)

for line in response.iter_lines():
    if line:
        print(line.decode())`;

  const curl = `curl -X POST "${apiBase}/v1/chat/completions" \\
  -H "Authorization: Bearer ${key}" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "openai/gpt-4o-mini",
    "messages": [{"role": "user", "content": "Hello!"}],
    "stream": true
  }'`;

  return (
    <div className="space-y-4">
      <h2 className="font-semibold text-white">Integration Guide</h2>
      <div className="space-y-3">
        <h3 className="text-sm text-gray-400">Python</h3>
        <pre className="bg-gray-950 border border-gray-700 rounded-lg p-4 text-xs text-green-300 overflow-x-auto">
          {python}
        </pre>
      </div>
      <div className="space-y-3">
        <h3 className="text-sm text-gray-400">cURL</h3>
        <pre className="bg-gray-950 border border-gray-700 rounded-lg p-4 text-xs text-green-300 overflow-x-auto">
          {curl}
        </pre>
      </div>
    </div>
  );
}
