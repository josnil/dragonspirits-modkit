# encoding: utf-8
module DSMods
  class << self
    def address(slot,arg)
      return [slot,arg.to_i] unless arg.include?(':')
      slug,kind,num=arg.split(':')
      p=@projects.values.find{|x|x['slug']==slug}
      raise "Missing reference #{arg}" unless p && p.fetch(kind).any?{|r|r['id']==num.to_i}
      [p['slot'],num.to_i]
    end
    def resolve(arg)
      gid(*address(nil,arg))
    end
    def load_order
      mods={}
      slots={}
      order=[]
      visiting={}
      Dir.glob('Mods/*.json').sort.each do |path|
        p=Reader.new(path).parse
        next unless p['enabled']==true
        n=p['slug']
        raise "Invalid namespace #{path}" unless n =~ /\A[a-z][a-z0-9_]{0,31}\z/ && File.basename(path,'.json')==n
        raise "Slot conflict #{n}" if slots[p['slot']]
        slots[p['slot']]=true
        mods[n]=[path,p]
      end
      visit=lambda do |n|
        raise "Dependency cycle #{n}" if visiting[n]
        pair=mods.fetch(n)
        return if order.include?(pair)
        visiting[n]=true
        p=pair.last
        (p['conflicts'] || []).each{|key|raise "Conflict #{n} / #{key}" if mods[key]}
        (p['dependencies'] || {}).sort.each do |key,v|
          raise "#{n} requires #{key}" unless mods[key]
          version=mods[key].last['version'] || '1.0.0'
          raise "#{key} needs #{v}" if (version.split('.').map(&:to_i) <=> v.split('.').map(&:to_i))<0
          visit.call(key)
        end
        visiting.delete(n)
        order << pair
      end
      mods.keys.sort.each{|n|visit.call(n)}
      order
    rescue StandardError => e
      log("Dependency error #{e.inspect}")
      msgbox("MOD 配置错误，请在管理器修复后重启。\n#{e.message}")
      exit
    end
    def index_combat
      @ai,@events,@effects={},{},{}
      @projects.each do |slot,p|
        ([p]+(p['plugins'] || []).select{|x|x['enabled']}).each do |layer|
          (layer['ai'] || []).each{|r|(@ai[gid(slot,r['dragon'])] ||= []) << r}
          (layer['states'] || []).each{|r|@effects[gid(slot,r['id'])]=r}
          (layer['rules'] || []).each do |r|
            (@events[r['event']] ||= []) << [slot,gid(slot,r['owner']),r]
          end
        end
      end
    end
    def matches(r,a,b,turn)
      n=r['threshold']
      case r['when']
      when '总是' then true
      when '自身生命≤' then a.hp*100<=a.mhp*n
      when '对手生命≤' then b && b.hp*100<=b.mhp*n
      when '自身SP≥' then a.sp>=n
      when '自身SP≤' then a.sp<=n
      when '第N次' then turn==n
      when '每N次' then turn%n==0
      end
    end
    def pick_move(a,b,turn,original)
      id=a.creature_id
      return original unless @ai[id] || @local[['ai',id]]
      usable=(1..4).select do |i|
        n=a.skills[i-1]
        n && $data_skills[n] && a.skill_can_use($data_skills[n])
      end
      return original if usable.empty?
      move=lambda{|i|$data_skills[a.skills[i-1]]}
      selected=hook('ai',id,a,b,usable.dup,turn)
      return move.call(selected) if selected.is_a?(Integer) && usable.include?(selected)
      (@ai[id] || []).each do |r|
        next unless matches(r,a,b,turn)
        action=r['action']
        case action
        when '原作决定' then return original
        when '最高威力' then return move.call(usable.max_by{|i|move.call(i).power.to_i})
        when '最低消耗' then return move.call(usable.min_by{|i|a.sp_cost_prime(move.call(i))})
        else
          i=action[1].to_i
          return move.call(i) if usable.include?(i)
        end
      end
      original
    rescue StandardError => e
      log("AI fallback #{e.inspect}")
      original
    end
    attr_reader :events,:effects
  end
end

class Scene_Battle
  def ds_unit(a)
    @ds_units ||= {}
    @ds_units[a] ||= {:turn=>1,:states=>{},:used=>{}}
  end
  def ds_mod_power(a)
    return 1.0 unless @ds_units && @ds_units[a]
    rate=100
    ds_unit(a)[:states].each_key{|id|rate+=DSMods.effects[id]['power']}
    [rate,0].max/100.0
  end
  def ds_change_hp(a,n)
    a.hp=[[a.hp+(a.mhp*n/100.0).to_i,1].max,a.mhp].min if a.hp>0
  end
  def ds_emit(event,a,b,skill=nil)
    return unless a && a.hp>0
    data=ds_unit(a)
    DSMods.hook('battle',a.creature_id,event,a,b,skill,data[:turn])
    (DSMods.events[event] || []).each do |slot,id,r|
      next if data[:used][r.object_id]
      ok=case r['kind']
      when 'dragons' then id==a.creature_id
      when 'skills' then skill && id==skill.id
      when 'talents' then (a.instance_variable_get(:@active_talents) || []).include?(id) && a.talent?(id)
      when 'relics' then a.hold_item && a.hold_item.id==id && a.item?(id)
      end
      next unless ok && DSMods.matches(r,a,b,data[:turn])
      t=r['target']=='自己' ? a : b
      next unless t && t.hp>0
      n=r['value']
      case r['effect']
      when '附加状态'
        key=DSMods.gid(slot,n)
        ds_unit(t)[:states][key]=DSMods.effects.fetch(key)['duration']
      when '解除状态' then ds_unit(t)[:states].delete(DSMods.gid(slot,n))
      when '回复%' then ds_change_hp(t,n)
      when '削减%' then ds_change_hp(t,-n)
      end
      data[:used][r.object_id]=true if r['once']=='是'
    end
  rescue StandardError => e
    DSMods.log("Event #{event} #{e.inspect}")
  end
  alias ds_original_swap perform_afterswap
  def perform_afterswap(c,side)
    result=ds_original_swap(c,side)
    ds_emit('登场',c,creature[!side]) if DSMods.profile
    result
  end
  alias ds_original_cast cast_skill
  def cast_skill(side,skill,recur=true,with_popup=true)
    a,b=creature[side],creature[!side]
    unless DSMods.profile && recur && !@escaping && a && b && a.hp>0 && b.hp>0 && skill
      return ds_original_cast(side,skill,recur,with_popup)
    end
    data=ds_unit(a)
    if !side && a.skills.include?(skill.id)
      skill=DSMods.pick_move(a,b,data[:turn],skill)
    end
    ds_emit('出招前',a,b,skill)
    result=ds_original_cast(side,skill,recur,with_popup)
    ds_emit('出招后',a,b,skill)
    if b.hp>0
      ds_emit('受击后',b,a,skill)
    else
      ds_emit('击败',a,b,skill)
    end
    data[:states].keys.each do |key|
      ds_change_hp(a,DSMods.effects[key]['regen'])
      data[:states].delete(key) if (data[:states][key]-=1)<=0
    end
    data[:turn]+=1
    result
  end
end
