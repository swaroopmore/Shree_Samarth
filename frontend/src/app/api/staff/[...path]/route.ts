import { NextRequest } from "next/server";
import { staffGateway } from "@/lib/staff-server";

type Context = { params: Promise<{ path: string[] }> };
async function handle(request: NextRequest, context: Context) {
  return staffGateway(request, (await context.params).path.join("/"));
}
export { handle as GET, handle as POST, handle as PATCH };
