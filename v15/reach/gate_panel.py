"""在当前 Blender 进程提供升降闸板的按钮，保持工程中默认的防御状态。"""

import bpy


class SG_OT_Sluice(bpy.types.Operator):
    bl_idname = "sg.toggle_sluice"
    bl_label = "切换北水闸"
    bl_options = {"REGISTER", "UNDO"}
    opened: bpy.props.BoolProperty(name="开启", default=False)

    def execute(self, context):
        obj = context.scene.objects.get("SM_Sluice_Blade")
        if obj is None or not obj.get("lift_m"):
            self.report({"ERROR"}, "此工程缺少北闸升降板")
            return {"CANCELLED"}
        obj.location.z = float(obj["lift_m"]) if self.opened else 0.0
        context.view_layer.update()
        return {"FINISHED"}


class SG_PT_Sluice(bpy.types.Panel):
    bl_idname = "SG_PT_Sluice"
    bl_label = "码头 · 北水闸"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "水闸"

    @classmethod
    def poll(cls, context):
        return "SM_Sluice_Blade" in context.scene.objects

    def draw(self, context):
        layout = self.layout
        obj = context.scene.objects["SM_Sluice_Blade"]
        layout.label(text=f"提升高度   {obj.location.z:.3f} m")
        row = layout.row(align=True)
        row.operator("sg.toggle_sluice", text="闭闸").opened = False
        row.operator("sg.toggle_sluice", text="开闸").opened = True
        layout.label(text="仅调整当前水闸，不改变陆路门扇。")


def register():
    for item in (SG_OT_Sluice, SG_PT_Sluice):
        bpy.utils.register_class(item)
