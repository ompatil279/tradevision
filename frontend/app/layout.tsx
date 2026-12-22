import "./globals.css";
export const metadata = {
  title: "TradeVision AI | Market intelligence",
  description: "Local market intelligence research workspace",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
