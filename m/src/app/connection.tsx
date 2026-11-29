import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { ChevronLeft } from 'lucide-react-native';
import { router } from 'expo-router';
import { useI18n } from '@/lib/i18n-context';
import { getSignedInEmail, signInWithEmail, signOutUser, signUpWithEmail, testConnection } from '@/lib/supabase';
import { useTheme } from '@/lib/theme-context';
export default function ConnectionScreen() {
  const { language } = useI18n(); const { colors } = useTheme(); const cs = language === 'cs';
  const [currentEmail, setCurrentEmail] = useState<string | null>(null);
  const [mode, setMode] = useState<'login'|'register'>('login');
  const [email, setEmail] = useState(''); const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false); const [error, setError] = useState<string | null>(null);
  useEffect(() => { void getSignedInEmail().then(setCurrentEmail); }, []);
  const handleSignOut = async () => { await signOutUser(); setCurrentEmail(null); router.back(); };
  const submit = async () => {
    if (!email.trim() || password.length < 8) { setError(cs ? 'Zadej e-mail a heslo (min. 8 znaků).' : 'Enter email and password (min 8 chars).'); return; }
    setBusy(true); setError(null);
    try { if (mode === 'register') await signUpWithEmail(email, password); else await signInWithEmail(email, password); await testConnection(); router.back(); }
    catch (e) { setBusy(false); setError(e instanceof Error ? e.message : String(e)); }
  };
  return (<SafeAreaView edges={['top']} className="flex-1 bg-canvas"><ScrollView contentContainerStyle={{padding:20}} keyboardShouldPersistTaps="handled">
    <View className="flex-row items-center gap-3"><Pressable onPress={()=>router.back()} className="h-9 w-9 items-center justify-center rounded-full border border-hairline bg-surface"><ChevronLeft size={18} color={colors.ink}/></Pressable><Text className="text-[15px] font-semibold text-ink">{cs?'Účet FramePulse':'FramePulse Account'}</Text></View>
    {currentEmail ? (<View className="mt-6 rounded-2xl border border-hairline bg-surface p-4">
      <Text className="text-[10px] uppercase text-faint">{cs?'Přihlášený účet':'Signed in as'}</Text>
      <Text className="mt-1.5 text-[14px] font-medium text-ink">{currentEmail}</Text>
      <Pressable onPress={()=>{void handleSignOut();}} className="mt-4 self-start rounded-full border border-hairline bg-raised px-4 py-2"><Text className="text-[12px] font-semibold text-danger">{cs?'Odhlásit se':'Sign Out'}</Text></Pressable>
    </View>) : (<>
    <View className="mt-6 flex-row gap-2"><Pressable onPress={()=>setMode('login')} className={`flex-1 items-center rounded-xl border py-2.5 ${mode==='login'?'border-accent bg-surface':'border-hairline bg-surface/50'}`}><Text className="text-[12px] font-semibold text-ink">{cs?'Přihlášení':'Sign In'}</Text></Pressable><Pressable onPress={()=>setMode('register')} className={`flex-1 items-center rounded-xl border py-2.5 ${mode==='register'?'border-accent bg-surface':'border-hairline bg-surface/50'}`}><Text className="text-[12px] font-semibold text-ink">{cs?'Registrace':'Sign Up'}</Text></Pressable></View>
    <View className="mt-4 rounded-2xl border border-hairline bg-surface p-4"><Text className="text-[10px] uppercase text-faint">E-mail</Text><TextInput value={email} onChangeText={setEmail} placeholder="player@example.com" placeholderTextColor={colors.faint} autoCapitalize="none" keyboardType="email-address" className="mt-1.5 text-[14px] text-ink"/></View>
    <View className="mt-3 rounded-2xl border border-hairline bg-surface p-4"><Text className="text-[10px] uppercase text-faint">{cs?'Heslo':'Password'}</Text><TextInput value={password} onChangeText={setPassword} placeholder="••••••••" placeholderTextColor={colors.faint} secureTextEntry className="mt-1.5 text-[14px] text-ink"/></View>
    <Pressable onPress={()=>{void submit();}} disabled={busy} className="mt-5 flex-row items-center gap-2 self-start rounded-full border border-hairline bg-raised px-5 py-2.5">{busy?<ActivityIndicator size="small" color={colors.ink}/>:null}<Text className="text-[12px] font-semibold text-ink">{mode==='register'?(cs?'Vytvořit účet':'Create Account'):(cs?'Přihlásit se':'Sign In')}</Text></Pressable>
    {error?<View className="mt-3 rounded-2xl border border-danger/30 bg-surface p-3.5"><Text className="text-[12px] text-danger">{error}</Text></View>:null}</>)}
  </ScrollView></SafeAreaView>);
}
