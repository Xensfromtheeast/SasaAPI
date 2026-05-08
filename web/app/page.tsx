"use client";
import { useSession, signIn, signOut } from "next-auth/react";
import { BalanceCard } from "@/components/BalanceCard";
import { StkPushForm } from "@/components/StkPushForm";
import { ApiKeyDisplay } from "@/components/ApiKeyDisplay";
import { CodeSnippets } from "@/components/CodeSnippets";

export default function Dashboard() {
  const { data: session, status } = useSession();

  if (status === "loading") {
    return <div className="text-gray-400 text-sm">Loading…</div>;
  }

  if (!session) {
    return (
      <div className="flex flex-col items-center justify-center py-24 space-y-6">
        <h1 className="text-3xl font-bold text-white">MpesaAI Developer Console</h1>
        <p className="text-gray-400 text-center max-w-md">
          Access OpenRouter AI models. Pay with M-Pesa. No credit card required.
        </p>
        <div className="flex gap-4">
          <button
            onClick={() => signIn("github")}
            className="bg-white text-gray-900 font-semibold px-6 py-3 rounded-xl hover:bg-gray-100 transition-colors"
          >
            Sign in with GitHub
          </button>
          <button
            onClick={() => signIn("google")}
            className="bg-blue-600 text-white font-semibold px-6 py-3 rounded-xl hover:bg-blue-500 transition-colors"
          >
            Sign in with Google
          </button>
        </div>
      </div>
    );
  }

  const apiKey = (session as any).apiKey ?? null;

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Developer Console</h1>
          <p className="text-gray-400 text-sm mt-1">{session.user?.email}</p>
        </div>
        <button
          onClick={() => signOut()}
          className="text-sm text-gray-400 hover:text-white transition-colors"
        >
          Sign out
        </button>
      </div>

      <BalanceCard apiKey={apiKey} />
      <StkPushForm apiKey={apiKey} />
      <ApiKeyDisplay apiKey={apiKey} />
      <CodeSnippets apiKey={apiKey} />
    </div>
  );
}
