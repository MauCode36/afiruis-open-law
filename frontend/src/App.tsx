import { useState, useCallback } from 'react'
import { ThemeProvider } from '@/components/theme-provider'
import { AppHeader } from '@/components/layout/AppHeader'
import { AppSidebar } from '@/components/layout/AppSidebar'
import { MobileNavSheet } from '@/components/layout/MobileNavSheet'
import { HeroZeroState } from '@/components/home/HeroZeroState'
import { ChatContainer } from '@/components/chat/ChatContainer'
import { ArtifactPanel } from '@/components/artifact/ArtifactPanel'
import { useSessions } from '@/hooks/useSessions'
import { useAfiruisStream } from '@/hooks/useAfiruisStream'
import type { MateriaLegal } from '@/types/jurisprudencia'
import type { ChatMessage } from '@/types/chat'

export function AfiruisWorkspace() {
  const [isSidebarOpen, setIsSidebarOpen] = useState(true)
  const [isMobileNavOpen, setIsMobileNavOpen] = useState(false)
  const [selectedArtifactId, setSelectedArtifactId] = useState<string | number | null>(null)

  const {
    sessions,
    activeSessionId,
    activeSession,
    selectedMateria,
    setSelectedMateria,
    createNewSession,
    selectSession,
    deleteSession,
    clearAllSessions,
    updateMessageInSession,
    resetToZeroState,
  } = useSessions()

  const { isStreaming, startStream, stopStreaming } = useAfiruisStream({
    onMessageUpdate: (msg: ChatMessage, sessionId?: string) => {
      const targetId = sessionId || activeSessionId
      if (targetId) {
        updateMessageInSession(msg, targetId)
      }
    },
    onCompleted: (finalMsg: ChatMessage, sessionId?: string) => {
      const targetId = sessionId || activeSessionId
      if (targetId) {
        updateMessageInSession(finalMsg, targetId)
      }
    },
  })

  const handleSendMessage = useCallback(
    (query: string, materia?: MateriaLegal) => {
      const mat = materia || selectedMateria
      let session = activeSession

      if (!session) {
        session = createNewSession(mat)
      }

      const userMsg: ChatMessage = {
        id: `user-${Date.now()}`,
        role: 'user',
        content: query,
        timestamp: Date.now(),
        materia: mat,
      }

      updateMessageInSession(userMsg, session.id)
      startStream(query, session.id, mat)
    },
    [activeSession, selectedMateria, createNewSession, updateMessageInSession, startStream]
  )

  const handleNewChat = () => {
    stopStreaming()
    resetToZeroState()
  }

  const handleOpenArtifact = (id: string | number) => {
    setSelectedArtifactId(id)
  }

  const hasMessages = Boolean(activeSession && activeSession.messages.length > 0)

  return (
    <div className="h-screen h-[100dvh] bg-background text-foreground flex flex-col antialiased overflow-hidden">
      {/* Header Superior */}
      <AppHeader
        onNewChat={handleNewChat}
        onToggleSidebar={() => setIsSidebarOpen(!isSidebarOpen)}
        onOpenMobileNav={() => setIsMobileNavOpen(true)}
        isSidebarOpen={isSidebarOpen}
        hasActiveSession={hasMessages}
      />

      {/* Cuerpo Principal */}
      <div className="flex flex-1 overflow-hidden relative">
        {/* Sidebar de Escritorio */}
        <AppSidebar
          sessions={sessions}
          activeSessionId={activeSessionId}
          onSelectSession={(id) => {
            selectSession(id)
            setSelectedArtifactId(null)
          }}
          onNewChat={handleNewChat}
          onDeleteSession={deleteSession}
          onClearAll={clearAllSessions}
          isOpen={isSidebarOpen}
        />

        {/* Drawer Móvil */}
        <MobileNavSheet
          isOpen={isMobileNavOpen}
          onClose={() => setIsMobileNavOpen(false)}
          sessions={sessions}
          activeSessionId={activeSessionId}
          selectedMateria={selectedMateria}
          onSelectMateria={setSelectedMateria}
          onSelectSession={(id) => {
            selectSession(id)
            setSelectedArtifactId(null)
          }}
          onNewChat={handleNewChat}
          onDeleteSession={deleteSession}
          onClearAll={clearAllSessions}
        />

        {/* Vista Principal: Hero o Chat Activo */}
        <main className="flex-1 flex flex-col min-w-0 h-full overflow-hidden relative">
          {!hasMessages ? (
            <HeroZeroState
              onSubmit={handleSendMessage}
              isStreaming={isStreaming}
              onStopStreaming={stopStreaming}
              currentMateria={selectedMateria}
              onSelectMateria={setSelectedMateria}
            />
          ) : (
            <ChatContainer
              session={activeSession!}
              onSendMessage={handleSendMessage}
              isStreaming={isStreaming}
              onStopStreaming={stopStreaming}
              onClearSession={() => {
                if (activeSessionId) deleteSession(activeSessionId)
              }}
              onOpenArtifact={handleOpenArtifact}
              onSelectMateria={setSelectedMateria}
            />
          )}
        </main>

        {/* Panel Lateral de Artifact / Resolución */}
        <ArtifactPanel
          isOpen={Boolean(selectedArtifactId)}
          onClose={() => setSelectedArtifactId(null)}
          identificador={selectedArtifactId}
        />
      </div>
    </div>
  )
}

export default function App() {
  return (
    <ThemeProvider defaultTheme="system" storageKey="afiruis-theme">
      <AfiruisWorkspace />
    </ThemeProvider>
  )
}
