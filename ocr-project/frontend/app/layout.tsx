import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Document OCR Viewer",
  description: "Layout-aware OCR for scanned PDFs and images.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
