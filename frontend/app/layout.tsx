import type { Metadata } from "next";
import "./styles.css";

export const metadata: Metadata = {
  title: "MediOptima AI | إدارة العيادات والمواعيد",
  description: "منصة ثنائية اللغة لإدارة المواعيد وتحسين عمليات العيادة.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="ar" dir="rtl"><body>{children}</body></html>;
}
