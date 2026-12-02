import { afterEach, expect, test, vi } from "vitest";
import { getSetups } from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
});

test("getSetups builds the query", async () => {
  const fetchMock = vi.fn(async () => new Response(JSON.stringify({ setups: [] }), { status: 200 }));
  vi.stubGlobal("fetch", fetchMock);
  await getSetups("100", "haven");
  expect(fetchMock).toHaveBeenCalledWith("/api/setups?team_id=100&map=haven", expect.anything());
});
