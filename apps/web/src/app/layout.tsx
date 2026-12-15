import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Enterprise AI Hiring Platform",
  description:
    "Smart Recruitment Platform — AI Resume Screening, Adaptive Interviews, Live Coding Assessments & Explainable Hiring Reports",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
