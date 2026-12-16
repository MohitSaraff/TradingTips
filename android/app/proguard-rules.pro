# kotlinx.serialization keeps generated serializers
-keepattributes *Annotation*, InnerClasses
-keepclassmembers class com.tradingtips.app.data.** { *** Companion; }
-keepclasseswithmembers class com.tradingtips.app.data.** { kotlinx.serialization.KSerializer serializer(...); }
-keep,includedescriptorclasses class com.tradingtips.app.data.**$$serializer { *; }
