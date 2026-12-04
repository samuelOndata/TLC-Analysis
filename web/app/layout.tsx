import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "NYC Taxi Insight Hub",
  description: "Governed natural-language analytics for NYC Yellow Taxi data.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
