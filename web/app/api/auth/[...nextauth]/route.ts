import NextAuth, { AuthOptions } from "next-auth";
import GitHubProvider from "next-auth/providers/github";
import GoogleProvider from "next-auth/providers/google";

const INTERNAL_API_URL = process.env.INTERNAL_API_URL!;

export const authOptions: AuthOptions = {
  providers: [
    GitHubProvider({
      clientId: process.env.GITHUB_CLIENT_ID!,
      clientSecret: process.env.GITHUB_CLIENT_SECRET!,
    }),
    GoogleProvider({
      clientId: process.env.GOOGLE_CLIENT_ID!,
      clientSecret: process.env.GOOGLE_CLIENT_SECRET!,
    }),
  ],
  secret: process.env.NEXTAUTH_SECRET,
  callbacks: {
    async signIn({ user }) {
      try {
        const resp = await fetch(`${INTERNAL_API_URL}/api/users/sync`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: user.email,
            name: user.name,
            provider_id: user.id,
          }),
        });
        const data = await resp.json();
        // Store the one-time API key in the session on first login
        if (data.api_key) {
          (user as any).apiKey = data.api_key;
        }
      } catch {
        // Non-fatal — user can still log in, but won't have a wallet
      }
      return true;
    },
    async jwt({ token, user }) {
      if ((user as any)?.apiKey) {
        token.apiKey = (user as any).apiKey;
      }
      return token;
    },
    async session({ session, token }) {
      (session as any).apiKey = token.apiKey ?? null;
      return session;
    },
  },
};

const handler = NextAuth(authOptions);
export { handler as GET, handler as POST };
