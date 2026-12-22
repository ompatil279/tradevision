import Terminal from "@/components/terminal";
import { pages } from "@/lib/routes";
import { notFound } from "next/navigation";
export const dynamicParams = false;
export function generateStaticParams() {
  return pages.slice(1).map((section) => ({ section }));
}
export default async function Section({
  params,
}: {
  params: Promise<{ section: string }>;
}) {
  const { section } = await params;
  const page = pages.find((p) => p === section);
  if (!page) notFound();
  return <Terminal page={page} />;
}
