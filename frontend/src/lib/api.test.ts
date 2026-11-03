import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiRequest } from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("apiRequest", () => {
  it("uses the same-origin API route and includes the session cookie", async () => {
    const responseData = { status: "ok" };
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(responseData), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiRequest("/health")).resolves.toEqual(responseData);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/health",
      expect.objectContaining({ credentials: "include" }),
    );
  });

  it("exposes an API error message and status", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "Profile not found" }), { status: 404 }),
      ),
    );

    await expect(apiRequest("/admin/psychologists/99")).rejects.toMatchObject({
      name: "ApiError",
      message: "Profile not found",
      status: 404,
    } satisfies Partial<ApiError>);
  });
});
