# coding: utf-8
module DSMods
  def self.contract(r,id,slug)
    c=r['contract']
    return r['turns'].to_i>0 ? [2,:<=,r['turns']] : [1] unless c
    k=c['code']
    a=c['args'].dup
    if [2,3,7,13,15].include?(k)
      raise 'Invalid comparison' unless ['<=','>='].include?(a[0])
      a[0]=a[0].to_sym
    end
    a[1]/=100.0 if k==3
    a[0]/=100.0 if k==29
    a[0]=a[0].to_sym if [12,31].include?(k)
    a[-1]=%w[不限 物理 魔法 辅助].index(a[-1]) if [12,15,17].include?(k)
    a[-1]=a[-1]=='我方' if [20,33].include?(k)
    a[0]-=1 if k==34
    register_local(slug,'contracts',id,r['id']) if k==99
    [k]+a+[{:ds_contract=>id,:desc=>c['description']}]
  end
end

class Game_Party
  alias ds_native_pred_text pred_to_string
  def pred_to_string(pred)
    meta=pred && pred.last
    return ds_native_pred_text(pred) unless meta.is_a?(Hash) && meta[:ds_contract]
    return meta[:desc] unless meta[:desc].empty?
    ds_native_pred_text(pred[0...-1])
  rescue StandardError => e
    raise unless meta.is_a?(Hash) && meta[:ds_contract]
    DSMods.log("Contract text #{e.inspect}")
    '契约参数无效，请检查编号'
  end

  alias ds_native_satisfy satisfy_capture?
  def satisfy_capture?(pred)
    meta=pred && pred.last
    return ds_native_satisfy(pred) unless meta.is_a?(Hash) && meta[:ds_contract]
    k=pred[0]
    return ds_native_satisfy(pred[0...-1]) unless [51,52,99].include?(k)
    scene=SceneManager.scene
    foe=scene.iv_get(:@last_enemy)
    skills=@history.select{|it| it[0]==:skill}.map{|it| it[1]}
    return !!(skills.last && skills.last.category==1 && foe.iv_get(:@last_damage).to_i>=1000) if k==51
    return skills.map{|s|s.id}.uniq.size>=16 if k==52
    DSMods.hook('contracts',meta[:ds_contract],self,scene.creature[true],foe,skills,@history.size,@sp)==true
  rescue StandardError => e
    raise unless meta.is_a?(Hash) && meta[:ds_contract]
    DSMods.log("Contract failed #{e.inspect}")
    false
  end
end
