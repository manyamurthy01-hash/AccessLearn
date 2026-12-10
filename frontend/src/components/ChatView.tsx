import { useEffect, useRef, useState } from 'react';
import {
  Bot,
  ImagePlus,
  LoaderCircle,
  MessageCircle,
  Pencil,
  Plus,
  Send,
  Trash2,
  User,
} from 'lucide-react';
import {
  createChatConversation,
  deleteChatConversation,
  fetchChatConversation,
  fetchChatConversations,
  renameChatConversation,
  sendChatMessage,
  sendChatImageMessage,
} from '../api';
import { MarkdownBlock } from './MarkdownBlock';
import type { ChatConversation, ChatMessage } from '../types';

export function ChatView() {
  const [conversations, setConversations] = useState<ChatConversation[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [selectedImage, setSelectedImage] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    async function loadConversations() {
      try {
        setLoading(true);
        const result = await fetchChatConversations();
        if (!active) return;

        setConversations(result.conversations);

        if (result.conversations.length > 0) {
          setSelectedId(result.conversations[0].id);
        } else {
          const created = await createChatConversation();
          if (!active) return;
          setConversations([created]);
          setSelectedId(created.id);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Could not load conversations.');
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    loadConversations();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedId) {
      setMessages([]);
      return;
    }

    let active = true;

    async function loadMessages() {
      try {
        setError(null);
        const result = await fetchChatConversation(selectedId!);
        if (active) setMessages(result.messages);
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Could not load chat history.');
        }
      }
    }

    loadMessages();
    return () => {
      active = false;
    };
  }, [selectedId]);

  const handleNewChat = async () => {
    try {
      setError(null);
      const created = await createChatConversation();
      setConversations((prev) => [created, ...prev]);
      setSelectedId(created.id);
      setInput('');
      setSelectedImage(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create a conversation.');
    }
  };

  const handleSend = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const content = input.trim();

    if ((!content && !selectedImage) || !selectedId || sending) return;

    try {
      setSending(true);
      setError(null);
      setInput('');
      setSelectedImage(null);

      const result = selectedImage
        ? await sendChatImageMessage(selectedId, content, selectedImage)
        : await sendChatMessage(selectedId, content);
      setSelectedImage(null);

      setMessages((prev) => [
        ...prev,
        result.user_message,
        result.assistant_message,
      ]);

      setConversations((prev) =>
        prev.map((conversation) =>
          conversation.id === result.conversation.id
            ? result.conversation
            : conversation
        )
      );
    } catch (err) {
      setInput(content);
      setError(err instanceof Error ? err.message : 'Message could not be sent.');
    } finally {
      setSending(false);
    }
  };

  const handleRename = async (conversation: ChatConversation) => {
    const title = window.prompt('Enter a new conversation name:', conversation.title);
    if (!title?.trim()) return;

    try {
      const updated = await renameChatConversation(conversation.id, title.trim());
      setConversations((prev) =>
        prev.map((item) => item.id === updated.id ? updated : item)
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not rename conversation.');
    }
  };

  const handleDelete = async (conversation: ChatConversation) => {
    if (!window.confirm(`Delete "${conversation.title}"? This cannot be undone.`)) return;

    try {
      await deleteChatConversation(conversation.id);
      const remaining = conversations.filter((item) => item.id !== conversation.id);
      setConversations(remaining);

      if (selectedId === conversation.id) {
        if (remaining.length > 0) {
          setSelectedId(remaining[0].id);
        } else {
          const created = await createChatConversation();
          setConversations([created]);
          setSelectedId(created.id);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete conversation.');
    }
  };

  const selectedConversation = conversations.find(
    (conversation) => conversation.id === selectedId
  );

  return (
    <section className="flex h-[calc(100vh-9rem)] min-h-[560px] overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-slate-50 sm:w-72">
        <div className="border-b border-slate-200 p-4">
          <div className="mb-4 flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-purple-600 text-white">
              <MessageCircle className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">AI Chat</h2>
              <p className="text-xs text-slate-500">Your study assistant</p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleNewChat}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-3 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            New conversation
          </button>
        </div>

        <div className="flex-1 space-y-2 overflow-y-auto p-3">
          <p className="px-2 py-1 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Recent conversations
          </p>

          {loading && (
            <div className="flex items-center gap-2 px-2 py-4 text-sm text-slate-500">
              <LoaderCircle className="h-4 w-4 animate-spin" />
              Loading chats...
            </div>
          )}

          {!loading && conversations.map((conversation) => (
            <div
              key={conversation.id}
              className={`group flex items-center gap-1 rounded-xl border px-2 py-2 ${
                selectedId === conversation.id
                  ? 'border-indigo-100 bg-indigo-50'
                  : 'border-transparent hover:bg-white'
              }`}
            >
              <button
                type="button"
                onClick={() => setSelectedId(conversation.id)}
                className="min-w-0 flex-1 truncate px-1 text-left text-sm font-medium text-slate-700"
                title={conversation.title}
              >
                {conversation.title}
              </button>

              <button
                type="button"
                onClick={() => handleRename(conversation)}
                className="rounded-md p-1.5 text-slate-400 hover:bg-slate-200 hover:text-slate-700"
                aria-label="Rename conversation"
                title="Rename"
              >
                <Pencil className="h-3.5 w-3.5" />
              </button>

              <button
                type="button"
                onClick={() => handleDelete(conversation)}
                className="rounded-md p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                aria-label="Delete conversation"
                title="Delete"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>

        <div className="border-t border-slate-200 p-3 text-center text-xs text-slate-400">
          AccessLearn AI Assistant
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-slate-200 px-4 py-4 sm:px-6">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
            <Bot className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <h2 className="truncate text-sm font-bold text-slate-900">
              {selectedConversation?.title || 'New conversation'}
            </h2>
            <p className="text-xs text-slate-500">Powered by AccessLearn AI</p>
          </div>
        </header>

        <div className="flex-1 overflow-y-auto px-4 py-5 sm:px-6">
          {messages.length === 0 && !loading && (
            <div className="flex h-full min-h-64 flex-col items-center justify-center text-center">
              <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
                <Bot className="h-8 w-8" />
              </div>
              <h3 className="text-lg font-bold text-slate-900">How can I help you learn?</h3>
              <p className="mt-2 max-w-sm text-sm leading-relaxed text-slate-500">
                Ask questions, understand difficult topics, or get help studying your course materials.
              </p>
            </div>
          )}

          <div className="space-y-6">
            {messages.map((message) => (
              <div
                key={message.id}
                className={`flex gap-3 ${message.role === 'user' ? 'flex-row-reverse' : ''}`}
              >
                <div
                  className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${
                    message.role === 'assistant'
                      ? 'bg-indigo-100 text-indigo-700'
                      : 'bg-slate-200 text-slate-700'
                  }`}
                >
                  {message.role === 'assistant'
                    ? <Bot className="h-5 w-5" />
                    : <User className="h-5 w-5" />}
                </div>

                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm ${
                    message.role === 'user'
                      ? 'bg-indigo-600 text-white'
                      : 'border border-slate-200 bg-white'
                  }`}
                >
                  {message.role === 'assistant' ? (
                    <MarkdownBlock content={message.content} />
                  ) : (
                    <p className="whitespace-pre-wrap leading-relaxed">{message.content}</p>
                  )}
                </div>
              </div>
            ))}

            {sending && (
              <div className="flex items-center gap-3 text-sm text-slate-500">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-100 text-indigo-700">
                  <Bot className="h-5 w-5" />
                </div>
                <div className="flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-3">
                  <LoaderCircle className="h-4 w-4 animate-spin" />
                  AccessLearn is thinking...
                </div>
              </div>
            )}
          </div>

          {error && (
            <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {error}
            </div>
          )}
        </div>

        <form onSubmit={handleSend} className="border-t border-slate-200 bg-white p-4 sm:px-6">
          {selectedImage && (
            <div className="mb-2 flex items-center justify-between rounded-lg bg-indigo-50 px-3 py-2 text-sm text-indigo-700">
              <span className="truncate">Image: {selectedImage.name}</span>
              <button type="button" onClick={() => setSelectedImage(null)} className="ml-2 font-semibold hover:text-red-600">
                Remove
              </button>
            </div>
          )}
          <div className="flex items-end gap-2 rounded-2xl border border-slate-300 bg-white p-2 shadow-sm transition focus-within:border-indigo-400 focus-within:ring-2 focus-within:ring-indigo-100">
            <input
              ref={fileInputRef}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              className="hidden"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (!file) return;
                if (file.size > 8 * 1024 * 1024) {
                  setError('Image must be 8 MB or smaller.');
                  event.target.value = '';
                  return;
                }
                setError(null);
                setSelectedImage(file);
                event.target.value = '';
              }}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={sending || loading}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-indigo-600 transition hover:bg-indigo-50 disabled:opacity-50"
              aria-label="Attach image"
              title="Attach image"
            >
              <ImagePlus className="h-5 w-5" />
            </button>
            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }}
              placeholder="Ask AccessLearn anything..."
              rows={2}
              disabled={sending || loading}
              className="max-h-32 min-h-12 flex-1 resize-y border-0 bg-transparent px-2 py-2 text-sm text-slate-800 outline-none placeholder:text-slate-400 focus:ring-0 disabled:opacity-60"
            />
            <button
              type="submit"
              disabled={(!input.trim() && !selectedImage) || sending || !selectedId}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
              aria-label="Send message"
              title="Send message"
            >
              {sending
                ? <LoaderCircle className="h-5 w-5 animate-spin" />
                : <Send className="h-5 w-5" />}
            </button>
          </div>
          <p className="mt-2 text-center text-xs text-slate-400">
            Enter to send · Shift + Enter for a new line
          </p>
        </form>
      </div>
    </section>
  );
}

