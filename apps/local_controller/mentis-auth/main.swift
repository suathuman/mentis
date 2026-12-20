// mentis-auth — MENTIS onay imzalayıcısı (ADR-038, G43).
//
// İmza anahtarı Secure Enclave'de üretilir ve oradan ÇIKMAZ. Diskteki dosya yalnızca bu Mac'in Secure
// Enclave'inin kullanabileceği sarılı bir tutamaçtır. Anahtar `.userPresence` erişim denetimiyle üretilir:
// her imza için kullanıcı varlığını (Touch ID ya da oturum parolası) donanım ister. Python süreçleri
// anahtarı okuyamaz ve kullanıcı olmadan imza attıramaz.
//
// Kullanım:
//   mentis-auth check
//   mentis-auth enroll --key <dosya> [--no-presence]    (--no-presence: imza kimlik doğrulaması istemez; ADR-058 özerk kip)
//   mentis-auth pubkey --key <dosya>
//   mentis-auth sign   --key <dosya> --reason <metin>     (imzalanacak baytlar stdin'den)
// Çıktı: tek satır JSON. Çıkış kodu: 0 başarı, 2 kullanım, 3 kullanıcı iptali/kimlik doğrulanamadı, 4 diğer hata.

import CryptoKit
import Foundation
import LocalAuthentication

func out(_ obj: [String: Any]) {
    let data = try! JSONSerialization.data(withJSONObject: obj, options: [.sortedKeys])
    FileHandle.standardOutput.write(data)
    FileHandle.standardOutput.write("\n".data(using: .utf8)!)
}

func fail(_ code: Int32, _ message: String) -> Never {
    out(["ok": false, "error": message])
    exit(code)
}

func arg(_ name: String) -> String? {
    let a = CommandLine.arguments
    guard let i = a.firstIndex(of: name), i + 1 < a.count else { return nil }
    return a[i + 1]
}

func loadHandle(_ path: String) -> Data {
    guard let text = try? String(contentsOfFile: path, encoding: .utf8),
          let data = Data(base64Encoded: text.trimmingCharacters(in: .whitespacesAndNewlines)) else {
        fail(4, "anahtar tutamacı okunamadı: \(path)")
    }
    return data
}

guard CommandLine.arguments.count >= 2 else { fail(2, "komut gerekli: check | enroll | pubkey | sign") }
let command = CommandLine.arguments[1]

switch command {
case "check":
    let ctx = LAContext()
    var err: NSError?
    let canAuth = ctx.canEvaluatePolicy(.deviceOwnerAuthentication, error: &err)
    var bioErr: NSError?
    let canBio = LAContext().canEvaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, error: &bioErr)
    out(["ok": true, "secure_enclave": SecureEnclave.isAvailable, "device_owner_authentication": canAuth,
         "biometrics": canBio, "detail": err?.localizedDescription ?? ""])

case "enroll":
    guard let path = arg("--key") else { fail(2, "--key gerekli") }
    guard SecureEnclave.isAvailable else { fail(4, "Secure Enclave kullanılamıyor") }
    if FileManager.default.fileExists(atPath: path) { fail(4, "anahtar dosyası zaten var; üzerine yazılmaz: \(path)") }
    var cfErr: Unmanaged<CFError>?
    let presence = !CommandLine.arguments.contains("--no-presence")
    // Kimlik doğrulamasız anahtar da Secure Enclave'den çıkmaz; yalnızca her imzada kullanıcı varlığı aranmaz.
    let flags: SecAccessControlCreateFlags = presence ? [.privateKeyUsage, .userPresence] : [.privateKeyUsage]
    guard let access = SecAccessControlCreateWithFlags(
        kCFAllocatorDefault, kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly, flags, &cfErr)
    else { fail(4, "erişim denetimi oluşturulamadı") }
    do {
        let key = try SecureEnclave.P256.Signing.PrivateKey(accessControl: access)
        let handle = key.dataRepresentation.base64EncodedString()
        guard FileManager.default.createFile(atPath: path, contents: handle.data(using: .utf8),
                                             attributes: [.posixPermissions: 0o600]) else {
            fail(4, "anahtar dosyası yazılamadı: \(path)")
        }
        out(["ok": true, "kind": "LOCAL_SECURE_ENCLAVE", "presence_bound": presence,
             "public_key_pem": key.publicKey.pemRepresentation])
    } catch {
        fail(4, "anahtar üretilemedi: \(error.localizedDescription)")
    }

case "pubkey":
    guard let path = arg("--key") else { fail(2, "--key gerekli") }
    do {
        let key = try SecureEnclave.P256.Signing.PrivateKey(dataRepresentation: loadHandle(path))
        out(["ok": true, "kind": "LOCAL_SECURE_ENCLAVE", "presence_bound": !CommandLine.arguments.contains("--no-presence"),
             "public_key_pem": key.publicKey.pemRepresentation])
    } catch {
        fail(4, "anahtar bu cihazda açılamadı: \(error.localizedDescription)")
    }

case "sign":
    guard let path = arg("--key"), let reason = arg("--reason") else { fail(2, "--key ve --reason gerekli") }
    let message = FileHandle.standardInput.readDataToEndOfFile()
    guard !message.isEmpty else { fail(2, "imzalanacak veri stdin'den gelmeli") }
    let ctx = LAContext()
    ctx.localizedReason = reason
    ctx.touchIDAuthenticationAllowableReuseDuration = 0        // her onay için yeniden kimlik doğrulama
    do {
        let key = try SecureEnclave.P256.Signing.PrivateKey(dataRepresentation: loadHandle(path), authenticationContext: ctx)
        let sig = try key.signature(for: message)              // ECDSA P-256 / SHA-256; kullanıcı varlığını donanım ister
        out(["ok": true, "signature": sig.derRepresentation.base64EncodedString(), "auth_method": "LOCAL_REAUTH"])
    } catch {
        let ns = error as NSError
        let cancelled = ns.domain == LAError.errorDomain || ns.localizedDescription.lowercased().contains("cancel")
        fail(cancelled ? 3 : 4, "imza atılamadı: \(ns.localizedDescription) [\(ns.domain) \(ns.code)]")
    }

default:
    fail(2, "bilinmeyen komut: \(command)")
}
