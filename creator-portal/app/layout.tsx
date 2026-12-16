import '@fontsource-variable/nunito/index.css'
import '@fontsource-variable/plus-jakarta-sans/index.css'
import './styles.css'
import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'Pibzu Creator Studio',
  robots: { index: false, follow: false },
}

export default function Layout({children}: {children: React.ReactNode}) {
  return <html lang="en"><body className="creator">{children}</body></html>
}
