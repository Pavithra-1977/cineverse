import "@fontsource-variable/figtree";
import "@fontsource/big-shoulders-display/700.css";
import "@fontsource/big-shoulders-display/800.css";
import "./styles/main.scss";
import { QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router/dom";
import { queryClient } from "@/lib/queries";
import { router } from "@/routes/router";
import { watchSession } from "@/stores/session";

watchSession(() => queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== "cities" }));

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
