#include <cmath>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

#ifdef _WIN32
#include <windows.h>
#include <bcrypt.h>
#undef ZeroMemory
#undef CP_UTF8
#undef FILE_SHARE_READ
#else
#include <openssl/sha.h>
#endif

using std::string;
using uchar = unsigned char;
using ushort = unsigned short;
using uint = unsigned int;
using mql_ulong = std::uint64_t;
#define ulong mql_ulong

constexpr int WHOLE_ARRAY = -1, CP_UTF8 = 65001, CRYPT_HASH_SHA256 = 1;
constexpr int FILE_COMMON = 1, FILE_READ = 2, FILE_BIN = 4, FILE_SHARE_READ = 8;
constexpr int INVALID_HANDLE = -1;

int StringLen(const string &value) { return static_cast<int>(value.size()); }
ushort StringGetCharacter(const string &value, int position) {
    return position < StringLen(value) ? static_cast<uchar>(value[position]) : 0;
}
int StringFind(const string &value, const string &part) {
    const auto position = value.find(part);
    return position == string::npos ? -1 : static_cast<int>(position);
}
string StringSubstr(const string &value, int start, int count = -1) {
    return start < StringLen(value) ? value.substr(start, count) : "";
}
long long StringToInteger(const string &value) { return std::stoll(value); }
double StringToDouble(const string &value) { return std::strtod(value.c_str(), nullptr); }
int StringToCharArray(const string &value, std::vector<uchar> &out, int, int, int) {
    out.assign(value.begin(), value.end());
    out.push_back(0);
    return static_cast<int>(out.size());
}
string CharArrayToString(const std::vector<uchar> &bytes, int start, int size, int) {
    return string(bytes.begin() + start, bytes.begin() + start + size);
}
int ArrayResize(std::vector<uchar> &bytes, int size) { bytes.resize(size); return size; }
int CryptEncode(int, const std::vector<uchar> &input, const std::vector<uchar> &,
                std::vector<uchar> &output) {
    output.resize(32);
#ifdef _WIN32
    BCRYPT_ALG_HANDLE algorithm{};
    if (BCryptOpenAlgorithmProvider(&algorithm, BCRYPT_SHA256_ALGORITHM, nullptr, 0) != 0)
        return 0;
    BCRYPT_HASH_HANDLE hash{};
    const bool valid = BCryptCreateHash(algorithm, &hash, nullptr, 0, nullptr, 0, 0) == 0 &&
        BCryptHashData(hash, const_cast<uchar *>(input.data()), input.size(), 0) == 0 &&
        BCryptFinishHash(hash, output.data(), output.size(), 0) == 0;
    if (hash)
        BCryptDestroyHash(hash);
    BCryptCloseAlgorithmProvider(algorithm, 0);
    return valid ? 32 : 0;
#else
    return SHA256(input.data(), input.size(), output.data()) == nullptr ? 0 : 32;
#endif
}
string StringFormat(const char *format, int digit) {
    char buffer[3];
    std::snprintf(buffer, sizeof buffer, format, static_cast<unsigned>(digit) & 0xff);
    return buffer;
}
template<typename T> void ZeroMemory(T &value) { value = T{}; }
bool MathIsValidNumber(double value) { return std::isfinite(value); }
double MathAbs(double value) { return std::abs(value); }

std::ifstream file;
std::filesystem::path current_path;
bool FileIsExist(const string &name, int) { return std::filesystem::exists(name); }
int FileOpen(const string &name, int) {
    current_path = name;
    file.open(name, std::ios::binary);
    return file ? 1 : INVALID_HANDLE;
}
ulong FileSize(int) { return std::filesystem::file_size(current_path); }
uint FileReadArray(int, std::vector<uchar> &out, int, int count) {
    out.resize(count);
    file.read(reinterpret_cast<char *>(out.data()), count);
    return file.gcount();
}
ulong FileTell(int) { return file.tellg(); }
void FileClose(int) { file.close(); }

#include "SignalBridge.mqh"

int main(int argc, char **argv) {
    if (argc != 5)
        return 2;
    const AurumBridgeContext context = {
        "98765432", u8"Broker, \"Démo\"", "XAUUSDm", std::stol(argv[1]), std::stol(argv[2]),
        string(64, 'a'), std::stol(argv[3]), 120
    };
    AurumBridgeSignal signal;
    const string reason = AurumBridgeRead(context, signal);
    std::cout << reason << '\n' << signal.action << '\n';
    return reason == argv[4] && (reason == "BRIDGE_VALID" ? signal.action == "BUY" :
                                 signal.action.empty() && signal.expiry_utc == 0) ? 0 : 1;
}
