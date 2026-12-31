import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { RoutePlans } from "@/components/route-plans";
import type { Subscription } from "@/lib/subscriptions";

vi.mock("@/integrations/supabase/client", () => ({
  supabase: {
    auth: { getSession: async () => ({ data: { session: { access_token: "token-a" } } }) },
  },
}));

const fetchMock = vi.fn<typeof fetch>();
const reply = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status });
const tokyoRow = (row: Partial<Subscription>): Subscription => ({
  plan_name: "tokyo",
  route: "TPE-TYO",
  target_price: 10000,
  subscription_status: "active",
  current_period_end: "2027-01-31T08:00:00Z",
  ...row,
});
const account = (...subscriptions: Subscription[]) =>
  reply(200, { subscriptions, monthly_price: 300, test_mode: true });
const open = (address = "/app") =>
  render(
    <MemoryRouter initialEntries={[address]}>
      <RoutePlans />
    </MemoryRouter>,
  );
const card = async (city: RegExp) => within(await screen.findByRole("article", { name: city }));

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("Route plans", () => {
  it.each([
    ["active", "已訂閱", "更新目標價"],
    ["pending_payment", "未完成付款", "完成付款"],
    ["cancelled", "已取消", "更新目標價"],
    ["expired", "已結束", "重新訂閱"],
  ] as const)("shows a %s subscription as %s", async (status, badge, action) => {
    fetchMock.mockResolvedValueOnce(account(tokyoRow({ subscription_status: status })));
    open();
    const tokyo = await card(/東京/);
    expect(tokyo.getByText(badge)).toBeInTheDocument();
    expect(tokyo.getByRole("button", { name: action })).toBeInTheDocument();
    expect(tokyo.queryByRole("button", { name: "取消訂閱" }) !== null).toBe(status === "active");
    const seoul = await card(/首爾/);
    expect(seoul.queryByText(badge)).not.toBeInTheDocument();
    expect(seoul.getByText(/每月 NT\$300/)).toBeInTheDocument();
  });

  it("goes to ECPay with the login token and without an email", async () => {
    const write = vi.spyOn(document, "write").mockImplementation(() => {});
    vi.spyOn(document, "open").mockReturnValue(document as unknown as Window);
    vi.spyOn(document, "close").mockImplementation(() => {});
    fetchMock.mockResolvedValueOnce(account()).mockResolvedValueOnce(
      new Response("<form></form>", { headers: { "content-type": "text/html; charset=utf-8" } }),
    );
    open();
    const seoul = await card(/首爾/);
    fireEvent.change(seoul.getByRole("spinbutton"), { target: { value: "7000" } });
    fireEvent.click(seoul.getByRole("button", { name: "訂閱並付款" }));
    await vi.waitFor(() => expect(write).toHaveBeenCalledWith("<form></form>"));
    const [url, init] = fetchMock.mock.calls[1]!;
    expect(String(url)).toMatch(/\/subscribe$/);
    expect(init?.headers).toMatchObject({ Authorization: "Bearer token-a" });
    expect(JSON.parse(String(init?.body))).toEqual({ plan_name: "seoul", target_price: 7000 });
  });

  it("updates a paid subscription in place", async () => {
    fetchMock
      .mockResolvedValueOnce(account(tokyoRow({})))
      .mockResolvedValueOnce(reply(200))
      .mockResolvedValueOnce(account(tokyoRow({ target_price: 8000 })));
    open();
    const tokyo = await card(/東京/);
    fireEvent.change(tokyo.getByRole("spinbutton"), { target: { value: "8000" } });
    fireEvent.click(tokyo.getByRole("button", { name: "更新目標價" }));
    expect(await tokyo.findByText("NT$8,000")).toBeInTheDocument();
    expect(await tokyo.findByRole("status")).toHaveTextContent("已儲存");
  });

  it("cancels only after confirmation and keeps the paid period", async () => {
    fetchMock
      .mockResolvedValueOnce(account(tokyoRow({})))
      .mockResolvedValueOnce(reply(200))
      .mockResolvedValueOnce(account(tokyoRow({ subscription_status: "cancelled" })));
    open();
    const tokyo = await card(/東京/);
    fireEvent.click(tokyo.getByRole("button", { name: "取消訂閱" }));
    expect(fetchMock).toHaveBeenCalledTimes(1);
    fireEvent.click(tokyo.getByRole("button", { name: "確定取消" }));
    expect(await tokyo.findByText(/有效至 2027\/1\/31/)).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[1]!;
    expect(String(url)).toMatch(/\/cancel$/);
    expect(JSON.parse(String(init?.body))).toEqual({ route: "TPE-TYO" });
  });

  it("says the subscription is still active when cancelling fails", async () => {
    fetchMock.mockResolvedValueOnce(account(tokyoRow({}))).mockResolvedValueOnce(reply(502));
    open();
    const tokyo = await card(/東京/);
    fireEvent.click(tokyo.getByRole("button", { name: "取消訂閱" }));
    fireEvent.click(tokyo.getByRole("button", { name: "確定取消" }));
    expect(await tokyo.findByRole("alert")).toHaveTextContent("訂閱仍然有效");
  });

  it("waits for ECPay's confirmation before calling a payment successful", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    fetchMock
      .mockResolvedValueOnce(account(tokyoRow({ subscription_status: "pending_payment" })))
      .mockResolvedValueOnce(account(tokyoRow({})));
    open("/app?purchase=success&route=TPE-TYO");
    expect(await screen.findByText(/正在等綠界確認/)).toBeInTheDocument();
    await vi.advanceTimersByTimeAsync(3000);
    expect(await screen.findByText("付款成功，訂閱已生效。")).toBeInTheDocument();
  });

  it("asks the user to sign in again when the API rejects the login", async () => {
    fetchMock.mockResolvedValueOnce(reply(403));
    open();
    expect(await screen.findByRole("alert")).toHaveTextContent("重新登入");
  });
});
