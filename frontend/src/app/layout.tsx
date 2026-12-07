import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "مُعلّم — تعلّم بالحوار",
  description:
    "منصة تعليمية عربية للمرحلة الإعدادية: اقرأ الدرس المعتمد وتحادث مع مُعلّم ذكي مقيّد بمحتوى الدرس.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ar" dir="rtl">
      <body>{children}</body>
    </html>
  );
}
