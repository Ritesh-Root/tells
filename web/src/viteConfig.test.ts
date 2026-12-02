import { expect, test } from "vitest";
import { apiTarget } from "../vite.config";

test("the dev proxy targets the API on loopback at TELLS_API_PORT, default 8765", () => {
  expect(apiTarget(undefined)).toBe("http://127.0.0.1:8765");
  expect(apiTarget("8799")).toBe("http://127.0.0.1:8799");
});

test("a TELLS_API_PORT that is not a port number fails with a clear error", () => {
  for (const bad of ["", "80a", "evil.example:80", "0", "65536", " 8799"])
    expect(() => apiTarget(bad)).toThrow("TELLS_API_PORT");
});
