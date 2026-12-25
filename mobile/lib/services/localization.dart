/// Multilingual localized reminder & greeting strings (English, Hindi, Marathi).
class DccStrings {
  static String bedtimeReminder(String lang) {
    switch (lang) {
      case 'hi':
        return 'अब सोने का समय होने वाला है। कृपया अपने डेंचर की देखभाल की दिनचर्या का पालन करें और अपने दंत चिकित्सक की सलाह के अनुसार डेंचर निकालें।';
      case 'mr':
        return 'आता झोपण्याची वेळ होत आहे. कृपया तुमच्या डेंचरच्या काळजीची दैनंदिन पद्धत पाळा आणि तुमच्या दंतवैद्यांच्या सल्ल्यानुसार डेंचर काढून ठेवा.';
      default:
        return "It's almost bedtime. Please follow your denture-care routine and remove your denture as recommended by your dentist.";
    }
  }

  static String ttsLocale(String lang) {
    switch (lang) {
      case 'hi':
        return 'hi-IN';
      case 'mr':
        return 'mr-IN';
      default:
        return 'en-IN';
    }
  }

  static String languageLabel(String lang) {
    switch (lang) {
      case 'hi':
        return 'हिन्दी (Hindi)';
      case 'mr':
        return 'मराठी (Marathi)';
      default:
        return 'English';
    }
  }
}
