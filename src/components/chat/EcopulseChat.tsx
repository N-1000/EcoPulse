// ===================================================
// ECOPULSE 2026 - components/chat/EcopulseChat.tsx
// Ventana del asistente "EcoPulse AI" (EarthAvatar).
// - Encabezado con avatar de pulso + nombre EcoPulse AI.
// - Preguntas sugeridas al iniciar la conversación.
// - "Prueba esto": recorrido por la cascada (solo en la demo con traza).
// - Píldoras de planes rápidos y entrada de texto.
//
// INTEGRACIÓN FUTURA: las respuestas se generan localmente desde
// `src/mock/chatData.ts`. Cuando exista el backend, se reemplaza la
// lógica de `respondTo()` por una llamada a POST /api/chat.
// ===================================================
import { useCallback, useEffect, useRef, useState } from 'react';
import { Check, Circle, MessageCircleQuestion, SendHorizontal, X } from 'lucide-react';
import EarthAvatar from '../common/EarthAvatar';
import type { DecisionTrace, Message, PageId, SuggestedOption, SuggestedQuestion, UIAction } from '../../types';

export interface QuickOption {
  label: string;
  emoji: string;
  query: string;
  responses: string[];
}

const WELCOME_MESSAGE = 'Hola, soy EcoPulse AI. ¿En qué puedo ayudarte hoy?';
const SUGGESTED_QUESTIONS: SuggestedQuestion[] = [
  { id: 'sq1', text: '¿Cuál es el nodo con mayor contaminación ahora mismo?' },
  { id: 'sq2', text: '¿Cuál será la calidad del aire mañana?' },
  { id: 'sq3', text: '¿Qué ruta es más saludable para salir a correr?' },
  { id: 'sq4', text: '¿Qué zonas verdes hay en Cali?' },
];

// Recorrido de la demo pública: una frase por cada salida de la cascada. Cada
// etiqueta promete un nivel; test_frases_fijas_demo.py lo fija con el modelo.
const PRUEBA_ESTO: { frase: string; etiqueta: string }[] = [
  { frase: 'buenos días', etiqueta: 'Nivel 0 · coincide exacto con una regla' },
  { frase: 'quiero ver el mapa', etiqueta: 'Nivel 1 · la reconoce por su significado' },
  { frase: '¿en dónde está lloviendo?', etiqueta: 'Pasa a Nivel 2 (IA generativa), apagado en la demo' },
];

// El bloque solo tiene sentido si cada respuesta trae la traza. El backend no
// lo anuncia antes de la primera respuesta, así que se decide en el build
// (pages.yml); tiene que ir a la par de EXPONER_TRAZA_MUADDIB en la VM.
const MOSTRAR_PRUEBA_ESTO = import.meta.env.VITE_MOSTRAR_TRAZA === 'true';

// El `query` es la phrase EXACTA que rules_nivel0.yaml espera para cada
// intención (match de cláusula completa, no substring -- ver MuadDib).
// El `label` que ve el usuario en el botón no tiene por qué coincidir.
const QUICK_OPTIONS: QuickOption[] = [
  { label: 'Plan Pance', emoji: '🏞️', query: 'pance', responses: [] },
  { label: 'Caminata Ecológica', emoji: '🥾', query: 'caminata', responses: [] },
  { label: 'Ruta en Bici', emoji: '🚴', query: 'bici', responses: [] },
  { label: 'Turístico / Borondo', emoji: '🗺️', query: 'borondo', responses: [] },
];

// --------------------------------------------------
// Helpers
// --------------------------------------------------
const generateId = (): string =>
  `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

const formatTime = (date: Date): string =>
  date.toLocaleTimeString('es-CO', { hour: 'numeric', minute: '2-digit', hour12: true });

// --------------------------------------------------
// Sub-componentes
// --------------------------------------------------

const TypingIndicator = ({ visible }: { visible: boolean }) => {
  if (!visible) return null;
  return (
    <div className="flex items-end gap-2 animate-fade-in">
      <EarthAvatar size={28} />
      <div className="bg-white border border-gray-100 rounded-2xl rounded-bl-sm px-4 py-3 shadow-sm">
        <div className="flex gap-1.5 items-center h-4">
          <span className="typing-dot w-1.5 h-1.5 rounded-full bg-gray-400 block" />
          <span className="typing-dot w-1.5 h-1.5 rounded-full bg-gray-400 block" />
          <span className="typing-dot w-1.5 h-1.5 rounded-full bg-gray-400 block" />
        </div>
      </div>
    </div>
  );
};

// Traza de MuadDib (solo si el backend la expone: demo pública). Muestra
// qué nivel de la cascada resolvió cada cláusula, sin LLM de por medio.
const NIVEL_LABEL: Record<number, string> = {
  0: 'Nivel 0 · reglas',
  1: 'Nivel 1 · embeddings',
  2: 'Nivel 2 · escalaría al LLM',
};

const TraceBadges = ({ trace }: { trace: DecisionTrace[] }) => (
  <div className="flex flex-col gap-1 mt-1.5 ml-1">
    {trace.map((d, i) => {
      const escalada = d.nivel === 2;
      const motivos = d.motivos_escalada.filter(m => m !== 'api_key_ausente');
      const detalle = escalada
        ? [
            'LLM desactivado en esta demo',
            d.candidato_descartado ? `candidato: ${d.candidato_descartado}` : null,
            motivos.length > 0 ? motivos.join(', ') : null,
          ]
        : [d.intencion, `conf. ${d.confianza.toFixed(2)}`];
      return (
        <div
          key={`${i}-${d.clausula}`}
          title={d.clausula ? `Cláusula: "${d.clausula}"` : undefined}
          className={`text-[10px] font-mono leading-snug px-2 py-1 rounded-md border w-fit max-w-full break-words ${
            escalada
              ? 'bg-[#D05A3F]/5 border-[#D05A3F]/30 text-[#A3412B]'
              : 'bg-[#2D6A4F]/5 border-[#2D6A4F]/25 text-[#2D6A4F]'
          }`}
        >
          <span className="font-semibold">MuadDib · {NIVEL_LABEL[d.nivel] ?? `Nivel ${d.nivel}`}</span>
          {detalle.filter(Boolean).map(t => ` · ${t}`).join('')}
        </div>
      );
    })}
  </div>
);

const MessageBubble = ({
  message,
  onOptionClick,
}: {
  message: Message;
  onOptionClick: (query: string) => void;
}) => {
  const isAI = message.sender === 'ecopulse-ai';

  if (isAI) {
    return (
      <div className="flex items-end gap-2 animate-bounce-in">
        <EarthAvatar size={28} />
        <div className="flex flex-col max-w-[85%]">
          <div className="bg-white/95 backdrop-blur-sm border border-gray-100 rounded-2xl rounded-bl-sm px-4 py-3 text-sm text-gray-700 leading-relaxed shadow-[0_2px_10px_rgba(0,0,0,0.04)]">
            {message.text}
          </div>
          {message.trace && message.trace.length > 0 && <TraceBadges trace={message.trace} />}
          <span className="text-[10px] text-gray-400 mt-1 ml-1">
            {formatTime(message.timestamp)}
          </span>

          {/* No se entendió el mensaje -- en vez de dejar a la persona sin
              salida, se sugieren preguntas que SÍ resuelven (ver
              test_suggest_options.py del backend: cada una está validada
              contra Nivel 0/1, nunca cae en este mismo fallback). */}
          {message.suggestedOptions && message.suggestedOptions.length > 0 && (
            <div className="flex flex-wrap gap-1.5 mt-2 ml-1">
              {message.suggestedOptions.map(opt => (
                <button
                  key={opt.query}
                  onClick={() => onOptionClick(opt.query)}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-white border border-gray-200 text-xs font-semibold text-gray-700 hover:border-lima hover:text-noche hover:bg-lima/10 transition-all"
                >
                  {opt.emoji && <span>{opt.emoji}</span>}
                  {opt.label}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-end gap-2 flex-row-reverse animate-bounce-in">
      <div className="flex flex-col items-end max-w-[85%]">
        <div className="bg-pastel/90 backdrop-blur-sm rounded-2xl rounded-br-sm px-4 py-3 text-sm text-gray-800 leading-relaxed shadow-[0_2px_10px_rgba(0,0,0,0.04)] border border-white/50">
          {message.text}
        </div>
        <span className="text-[10px] text-gray-400 mt-1 mr-1">
          {formatTime(message.timestamp)}
        </span>
      </div>
    </div>
  );
};

const PruebaEsto = ({
  enviadas,
  onProbar,
}: {
  enviadas: Set<string>;
  onProbar: (frase: string) => void;
}) => (
  <div className="animate-fade-in rounded-2xl border border-[#2D6A4F]/25 bg-[#2D6A4F]/5 p-3">
    <p className="text-[12px] font-bold text-[#2D6A4F]">Prueba esto</p>
    <p className="text-[11px] text-gray-600 leading-snug mt-0.5 mb-2">
      El asistente intenta entenderte primero con lo más barato. Toca una frase y mira,
      debajo de la respuesta, qué nivel la resolvió.
    </p>
    <div className="space-y-1.5">
      {PRUEBA_ESTO.map(({ frase, etiqueta }) => (
        <button
          key={frase}
          onClick={() => onProbar(frase)}
          className="w-full text-left px-3 py-1.5 rounded-xl bg-white border border-gray-200 hover:border-tangara hover:shadow-sm transition-all"
        >
          <span className="flex items-center justify-between gap-2 text-xs font-semibold text-gray-800">
            «{frase}»
            {enviadas.has(frase) && <Check size={13} className="flex-shrink-0 text-[#2D6A4F]" aria-label="Ya probada" />}
          </span>
          <span className="block text-[10px] text-gray-500 leading-snug">{etiqueta}</span>
        </button>
      ))}
    </div>
  </div>
);

// --------------------------------------------------
// Componente principal
// --------------------------------------------------
const INITIAL_MESSAGE: Message = {
  id: generateId(),
  sender: 'ecopulse-ai',
  text: WELCOME_MESSAGE,
  timestamp: new Date(),
};

interface EcopulseChatProps {
  /** Cierra la ventana del chat (controlada por el Layout). */
  onClose: () => void;
  currentPage?: string;                   // Le dice al agente en qué pantalla está el usuario
  onAction?: (action: UIAction) => void;  // Permite que el agente ejecute acciones genéricas en la UI
  onNavigate?: (page: PageId) => void;       // Permite cambiar la vista/página activa de la app
}

const EcopulseChat = ({ onClose, currentPage = 'inicio', onAction, onNavigate }: EcopulseChatProps) => {
  const [messages, setMessages] = useState<Message[]>([INITIAL_MESSAGE]);
  const [inputText, setInputText] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Las sugerencias se muestran solo al inicio de la conversación.
  const showSuggestions = messages.length <= 1;

  // "Prueba esto" sigue después de la primera respuesta, para poder tocar las
  // tres seguidas; se retira cuando ya se probaron todas.
  const enviadas = new Set(messages.filter(m => m.sender === 'user').map(m => m.text));
  const showPruebaEsto = MOSTRAR_PRUEBA_ESTO && PRUEBA_ESTO.some(p => !enviadas.has(p.frase));

  useEffect(() => {
    // Al abrir la demo no se baja al final: en un móvil dejaría "Prueba esto"
    // fuera de la vista.
    if (MOSTRAR_PRUEBA_ESTO && messages.length <= 1) return;
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isTyping]);

  const sendUserMessage = useCallback(async (text: string) => {
    if (!text.trim() || isTyping) return;

    const userMsg: Message = {
      id: generateId(),
      sender: 'user',
      text: text.trim(),
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMsg]);
    setInputText('');
    setIsTyping(true);

    try {
      // Importación dinámica o directa de askChatbot desde services/api
      const { askChatbot } = await import('../../services/api');
      const res = await askChatbot(text.trim(), currentPage);

      // suggest_options se extrae acá y se adjunta al mensaje -- se
      // renderiza como botones debajo de ESTE mensaje puntual (ver el
      // loop de render más abajo), no es un side-effect genérico como
      // navigate.
      const suggestOptionsAction = res.aiActions?.find(a => a.type === 'suggest_options');
      const suggestedOptions: SuggestedOption[] | undefined =
        suggestOptionsAction?.payload?.options as SuggestedOption[] | undefined;

      const aiMsg: Message = {
        id: generateId(),
        sender: 'ecopulse-ai',
        text: res.reply,
        timestamp: new Date(),
        aiActions: res.aiActions,
        suggestedOptions,
        trace: res.trace,
      };

      setMessages(prev => [...prev, aiMsg]);

      // Resto de acciones para la interfaz (navigate, etc.) -- suggest_options
      // ya se manejó arriba, no pasa por acá.
      if (res.aiActions && res.aiActions.length > 0) {
        res.aiActions.forEach(action => {
          if (action.type === 'suggest_options') return;
          if (action.type === 'navigate' && action.payload?.page && onNavigate) {
            onNavigate(action.payload.page);
            return;
          }
          if (onAction) {
            onAction(action);
          } else {
            console.warn(`[EcoPulse Chat] ai_action sin manejar: "${action.type}"`, action);
          }
        });
      }
    } catch (err) {
      console.error('[EcoPulse Chat] Error al conectar con el backend:', err);
      const fallbackMsg: Message = {
        id: generateId(),
        sender: 'ecopulse-ai',
        text: '¡Mirá ve! Tuve un inconveniente al consultar los datos en tiempo real. Intenta de nuevo en un momento, parcero. 🌿',
        timestamp: new Date(),
      };
      setMessages(prev => [...prev, fallbackMsg]);
    } finally {
      setIsTyping(false);
    }
  }, [isTyping, currentPage, onNavigate, onAction]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendUserMessage(inputText);
    }
  };

  const handleQuickOption = (option: QuickOption) => {
    sendUserMessage(option.query);
  };

  const handleSuggested = (q: SuggestedQuestion) => {
    sendUserMessage(q.text);
  };

  return (
    <div className="flex flex-col h-full bg-gray-50">
      {/* ---- Header con el logo del proyecto ---- */}
      <div className="flex-shrink-0 px-4 py-3.5 border-b border-gray-100 bg-white">
        <div className="flex items-center justify-between gap-2">
          {/* Avatar EcoPulse + nombre */}
          <div className="flex items-center gap-2.5 min-w-0">
            <EarthAvatar size={36} />
            <div className="min-w-0 leading-tight">
              <h2 className="text-[13px] font-black text-gray-900 truncate">
                EcoPulse AI
              </h2>
              <p className="text-[10px] text-[#2D6A4F] font-semibold tracking-wide truncate">
                Asistente de Calidad del Aire · Cali
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1.5 flex-shrink-0">
            <div className="flex items-center gap-1.5 mr-1">
              <Circle size={8} className="fill-green-500 text-green-500 animate-pulse-dot" />
              <span className="text-[11px] text-green-600 font-medium hidden sm:inline">Activo</span>
            </div>
            <button
              onClick={onClose}
              className="p-1.5 rounded-lg hover:bg-gray-100 text-gray-400 transition-colors"
              aria-label="Cerrar chat"
            >
              <X size={16} />
            </button>
          </div>
        </div>
        <p className="text-[11px] text-gray-400 mt-1.5">
          Tu guía inteligente de la red ambiental EcoPulse en Cali
        </p>
      </div>

      {/* ---- Historial de mensajes ---- */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
        {messages.map(msg => (
          <MessageBubble key={msg.id} message={msg} onOptionClick={sendUserMessage} />
        ))}

        {showPruebaEsto && !isTyping && (
          <PruebaEsto enviadas={enviadas} onProbar={sendUserMessage} />
        )}

        {/* Preguntas sugeridas (solo al inicio) */}
        {showSuggestions && !isTyping && (
          <div className="animate-fade-in">
            <p className="text-[11px] font-semibold text-gray-500 mb-2 flex items-center gap-1.5">
              <MessageCircleQuestion size={13} />
              Preguntas sugeridas
            </p>
            <div className="space-y-2">
              {SUGGESTED_QUESTIONS.map(q => (
                <button
                  key={q.id}
                  onClick={() => handleSuggested(q)}
                  className="w-full text-left px-3.5 py-2.5 rounded-xl bg-white border border-gray-200 text-xs text-gray-700 font-medium hover:border-tangara hover:text-tangara hover:shadow-sm transition-all"
                >
                  {q.text}
                </button>
              ))}
            </div>
          </div>
        )}

        <TypingIndicator visible={isTyping} />
        <div ref={messagesEndRef} />
      </div>

      {/* ---- Píldoras de planes rápidos (solo si existen opciones) ---- */}
      {QUICK_OPTIONS.length > 0 && (
        <div className="flex-shrink-0 px-4 py-3 border-t border-gray-100 bg-white">
          <div className="grid grid-cols-2 gap-2">
            {QUICK_OPTIONS.map(option => (
              <button
                key={option.label}
                onClick={() => handleQuickOption(option)}
                disabled={isTyping}
                className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold transition-all duration-150 disabled:opacity-50 disabled:cursor-not-allowed hover:scale-[1.02] active:scale-[0.98] bg-pastel text-tangara"
                aria-label={`Preguntar sobre ${option.label}`}
              >
                <span>{option.emoji}</span>
                <span className="truncate">{option.label}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* ---- Input de texto ---- */}
      <div className="flex-shrink-0 px-4 pb-4 pt-2 bg-white">
        <div className="flex items-center gap-2 bg-gray-50 rounded-2xl border border-gray-200 px-4 py-2.5 focus-within:border-tangara focus-within:ring-2 focus-within:ring-tangara/10 transition-all">
          <input
            type="text"
            value={inputText}
            onChange={e => setInputText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Escribe tu pregunta…"
            disabled={isTyping}
            className="flex-1 bg-transparent text-sm text-gray-700 placeholder-gray-400 outline-none disabled:opacity-60 min-w-0"
            aria-label="Escribe tu pregunta para Tangara AI"
          />
          <button
            onClick={() => sendUserMessage(inputText)}
            disabled={!inputText.trim() || isTyping}
            className="w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0 transition-all duration-150 disabled:opacity-40 disabled:cursor-not-allowed hover:scale-110 active:scale-95 bg-palma"
            aria-label="Enviar mensaje"
          >
            <SendHorizontal size={15} className="text-white" />
          </button>
        </div>
      </div>
    </div>
  );
};

export default EcopulseChat;
