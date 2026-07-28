import { createFileRoute } from "@tanstack/react-router";
import ChatPage from "@/pages/ChatPage";

const title = "Chat — Founder Decision Conversations | Biased AI";
const description =
  "Ask about a founder decision and continue past conversations, then jump into the full multi-founder debate at any point.";

export const Route = createFileRoute("/chat")({
  head: () => ({
    meta: [
      { title },
      { name: "description", content: description },
      { property: "og:title", content: title },
      { property: "og:description", content: description },
    ],
  }),
  component: ChatPage,
});