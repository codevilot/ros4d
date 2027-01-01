// Read the Cyclone profile without executing it. Only report domain selectors.
// Cyclone itself validates the DDS-specific settings at startup.
#include <tinyxml2.h>
#include <charconv>
#include <cstdio>
#include <string>
#include <cstring>
#include <strings.h>
using namespace tinyxml2;
static bool named(const char *s, const char *name) {
    return strcasecmp(s, name) == 0;
}
int main() {
    XMLDocument doc;
    std::string xml;
    char buf[4096];
    while (auto n = fread(buf, 1, sizeof buf, stdin)) xml.append(buf, n);
    if (doc.Parse(xml.data(), xml.size()) != XML_SUCCESS) {
        fprintf(stderr, "Invalid DDS XML at line %d\n", doc.ErrorLineNum());
        return 2;
    }
    auto root = doc.RootElement();
    if (!root || !named(root->Name(), "CycloneDDS")) {
        fprintf(stderr, "Expected a CycloneDDS XML document\n");
        return 2;
    }
    bool found = false;
    for (auto d = root->FirstChildElement(); d; d = d->NextSiblingElement()) {
        if (!named(d->Name(), "Domain")) continue;
        found = true;
        const char *id = nullptr;
        for (auto a = d->FirstAttribute(); a; a = a->Next())
            if (named(a->Name(), "Id")) id = a->Value();
        if (!id || named(id, "any")) { puts("any"); continue; }
        unsigned value = 0;
        auto end = id + strlen(id);
        auto result = std::from_chars(id, end, value);
        if (result.ec != std::errc{} || result.ptr != end || value > 232) {
            fprintf(stderr, "Expected a numeric Domain Id (0..232) or any\n");
            return 2;
        }
        printf("%u\n", value);
    }
    if (!found) puts("any");
}
