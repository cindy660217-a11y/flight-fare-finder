import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { RoutePlans } from "@/components/route-plans";

vi.mock("@/integrations/supabase/client", () => ({
  supabase: {
    auth: { getSession: async () => ({ data: { session: { access_token: "token-a" } } }) },
  },
}));

const fetchMock = vi.fn<typeof fetch>();
const reply = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status });
const open = () => render(<MemoryRouter><RoutePlans /></MemoryRouter>);

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

describe("Route plans", () => {
  it("shows the saved target only on the subscribed route", async () => {
    fetchMock.mockResolvedValueOnce(reply(200, { subscriptions: [{ plan_name: "tokyo", target_price: 10000 }] }));
    open();
    const tokyo = within(await screen.findByRole("article", { name: /東京/ }));
    const seoul = within(screen.getByRole("article", { name: /首爾/ }));
    expect(tokyo.getByText("已訂閱")).toBeInTheDocument();
    expect(tokyo.getByText("NT$10,000")).toBeInTheDocument();
    expect(tokyo.getByRole("button", { name: "更新目標價" })).toBeInTheDocument();
    expect(seoul.queryByText("已訂閱")).not.toBeInTheDocument();
  });

  it("subscribes with the login token and without an email", async () => {
    fetchMock
      .mockResolvedValueOnce(reply(200, { subscriptions: [] }))
      .mockResolvedValueOnce(reply(200, { plan_name: "seoul", target_price: 7000 }));
    open();
    const seoul = within(await screen.findByRole("article", { name: /首爾/ }));
    fireEvent.change(seoul.getByRole("spinbutton"), { target: { value: "7000" } });
    fireEvent.click(seoul.getByRole("button", { name: "開始追蹤" }));
    expect(await seoul.findByText("已訂閱")).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[1]!;
    expect(String(url)).toMatch(/\/subscribe$/);
    expect(init?.headers).toMatchObject({ Authorization: "Bearer token-a" });
    expect(JSON.parse(String(init?.body))).toEqual({ plan_name: "seoul", target_price: 7000 });
  });

  it("asks the user to sign in again when the API rejects the login", async () => {
    fetchMock.mockResolvedValueOnce(reply(403));
    open();
    expect(await screen.findByRole("alert")).toHaveTextContent("重新登入");
  });
});
