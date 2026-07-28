import { createFileRoute } from "@tanstack/react-router";
import HomePage from "@/pages/HomePage";

const title = "Biased AI — Ask Founders Who Actually Lived It";
const description =
  "Opinionated advice from founders who made the decision you're facing — their bias, their experience, their honest hindsight.";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title },
      { name: "description", content: description },
      { property: "og:title", content: title },
      { property: "og:description", content: description },
    ],
  }),
  component: HomePage,
});
