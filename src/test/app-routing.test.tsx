import { render, screen } from "@testing-library/react";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { describe, expect, it, vi } from "vitest";

import { routes } from "@/router";

vi.mock("@/integrations/supabase/client", () => ({
  supabase: {
    auth: {
      onAuthStateChange: () => ({ data: { subscription: { unsubscribe: () => {} } } }),
      getUser: async () => ({ data: { user: null }, error: null }),
    },
  },
}));

function open(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(<RouterProvider router={router} />);
  return router;
}

describe("App routing", () => {
  it.each([
    ["/", /機票降價/],
    ["/sign-in", /Welcome back/],
    ["/sign-up", /Create an account/],
    ["/does-not-exist", /404/],
  ])("opens %s directly", async (path, heading) => {
    open(path);
    expect(await screen.findByRole("heading", { level: 1, name: heading })).toBeInTheDocument();
  });

  it("sends signed-out visitors from /app to /sign-in", async () => {
    const router = open("/app");
    await screen.findByRole("heading", { name: /Welcome back/ });
    expect(router.state.location.pathname).toBe("/sign-in");
    expect(document.title).toContain("Sign in");
  });
});
